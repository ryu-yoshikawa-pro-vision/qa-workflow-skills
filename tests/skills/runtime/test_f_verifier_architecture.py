"""test-architecture-design の保存済みartifact検証入口（owner verifier用script）の検証。

scriptはJSON stdin / JSON stdoutのサブプロセスとして実際に呼び出す。承認の認証主体と
保存先の取得手段は未選定のため、ここでは呼出し側が渡す証拠の束縛と内部整合だけを確認する。
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "skills" / "qa-workflow" / "scripts"))
from owner_verifiers import VerificationFailed, _verify_architecture  # noqa: E402

SCRIPT = (
    REPO_ROOT
    / "skills"
    / "test-architecture-design"
    / "scripts"
    / "architecture_runtime.py"
)
EXAMPLE = (
    REPO_ROOT / "skills" / "test-architecture-design" / "assets" / "packet-example.json"
)
EXAMPLE_V2 = (
    REPO_ROOT
    / "skills"
    / "test-architecture-design"
    / "assets"
    / "packet-example-v2.json"
)

OWNER = "test-architecture-design"
SCOPE = "orders-release-q4"
ART = "artifact:arch-orders-r1"
REV = "arch-r1"
QA_ART = "artifact:qra-orders-r1"
QA_REV = "qra-r3"
QA_REF = f"{QA_ART}#QAR-001@{QA_REV}"
TARGET_CONFIRM = "item:order-confirm"
TARGET_PAYMENT = "item:order-payment"
ASSIGNMENT_APPROVAL_FIELDS = (
    "assignment_id",
    "target_ref",
    "target_kind",
    "qa_requirement_ref",
    "level",
    "test_type",
    "method",
    "verification_responsibility",
    "environment",
    "data",
    "runner_tool",
    "automation",
    "measurement",
    "selection_basis",
    "selection_reason",
    "basis_source_ids",
    "source_ids",
)


def canon(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def seal(packet: dict) -> dict:
    body = {key: value for key, value in packet.items() if key != "content_fingerprint"}
    packet["content_fingerprint"] = hashlib.sha256(canon(body)).hexdigest()
    return packet


def run_raw(raw: bytes) -> tuple[int, bytes, bytes]:
    with tempfile.TemporaryDirectory() as cwd:
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        completed = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT)],
            input=raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            env=env,
            check=False,
            timeout=60,
        )
        return completed.returncode, completed.stdout, completed.stderr


def call(request: dict) -> dict:
    code, out, err = run_raw(json.dumps(request, ensure_ascii=False).encode("utf-8"))
    self_check = (code, err)
    assert self_check == (0, b""), err
    return json.loads(out)


def codes(result: dict) -> set[str]:
    return {issue["code"] for issue in result.get("issues", [])}


def source(
    sid,
    role,
    owner,
    artifact_ref,
    revision,
    content,
    *,
    acquisition="取得済",
    approval="不要",
    evidence=None,
    local_id=None,
) -> dict:
    return {
        "source_id": sid,
        "role": role,
        "owner": owner,
        "scope": SCOPE,
        "artifact_ref": artifact_ref,
        "revision": revision,
        "content_hash": sha(content),
        "acquisition": acquisition,
        "approval_state": approval,
        "approval_evidence_ref": evidence,
        "local_id": local_id,
    }


def sources() -> list[dict]:
    rows = [
        source(
            "SRC-001",
            "qa_requirement",
            "test-requirements-analysis",
            QA_ART,
            QA_REV,
            "qra-content",
            approval="承認済み",
            evidence="evidence:qra-approval-r3",
            local_id="QAR-001",
        ),
        source(
            "SRC-002",
            "test_analysis",
            "test-analysis",
            "artifact:ta-orders-r2",
            "ta-r2",
            "ta-content",
        ),
    ]
    for row in rows:
        row["semantic_fingerprint"] = sha(f"meaning:{row['source_id']}:v1")
    return rows


def assignment(
    aid,
    target,
    level,
    basis,
    *,
    basis_sources=("SRC-002",),
    approval_id=None,
    disposition="確定",
    readiness="準備済み",
    downstream=None,
) -> dict:
    return {
        "assignment_id": aid,
        "target_ref": target,
        "target_kind": "test_item",
        "qa_requirement_ref": QA_REF,
        "level": level,
        "test_type": "業務フロー検証",
        "method": "自動実行",
        "verification_responsibility": "開発QA",
        "environment": "staging-orders",
        "data": "匿名化注文データ",
        "runner_tool": "CI runner",
        "automation": "自動",
        "measurement": "注文完了状態の観測",
        "selection_basis": basis,
        "selection_reason": None,
        "basis_source_ids": list(basis_sources),
        "source_ids": ["SRC-001"] + [sid for sid in basis_sources if sid != "SRC-001"],
        "approval_id": approval_id,
        "disposition": disposition,
        "readiness": readiness,
        "exclusion_reason": None,
        "downstream_refs": downstream
        if downstream is not None
        else [{"kind": "TC", "ref": "artifact:tc-orders-r1#TC-001@tc-r1"}],
    }


def priority(target, *, explicit=(), approved=(), default=(), conflict=None) -> dict:
    if explicit and approved and set(explicit) != set(approved):
        decision, levels = "未確定", sorted(set(explicit) | set(approved))
        conflict_text = conflict or "明示指定と承認済み割当の差を判断元へ戻す"
    else:
        conflict_text = None
        if explicit:
            decision, levels = "明示指定", list(explicit)
        elif approved:
            decision, levels = "承認済みarchitecture", list(approved)
        elif default:
            decision, levels = "test-analysis既定値", list(default)
        else:
            decision, levels = "未確定", []
    return {
        "target_ref": target,
        "explicit_levels": list(explicit),
        "approved_levels": list(approved),
        "default_levels": list(default),
        "levels": levels,
        "decision": decision,
        "conflict_resolution": conflict_text,
        "specialist_levels": [],
        "specialist_reason": None,
    }


def coverage_for(packet: dict, refs=(QA_REF,)) -> None:
    packet["requirement_coverage"] = []
    for ref in refs:
        ids = sorted(
            row["assignment_id"]
            for row in packet["assignments"]
            if row["qa_requirement_ref"] == ref
        )
        packet["requirement_coverage"].append(
            {
                "qa_requirement_ref": ref,
                "coverage": "割当済み" if ids else "未割当",
                "assignment_ids": ids,
                "exclusion_reason": None,
            }
        )


def base_packet() -> dict:
    packet = {
        "schema": "test-architecture-v2",
        "owner": OWNER,
        "artifact_ref": ART,
        "scope": SCOPE,
        "content_fingerprint": "0" * 64,
        "sources": sources(),
        "requirement_coverage": [],
        "assignments": [
            assignment("ARCH-001", TARGET_CONFIRM, "システム", "test-analysis既定値")
        ],
        "level_priority": [priority(TARGET_CONFIRM, default=["システム"])],
        "constraints": [],
        "open_items": [],
        "change_impacts": [],
    }
    for source_row in packet["sources"]:
        source_row["semantic_fingerprint"] = sha(
            f"meaning:{source_row['source_id']}:v1"
        )
    coverage_for(packet)
    return seal(packet)


def payment_packet(*, levels=("API", "システム")) -> dict:
    """承認済み割当（同一target・複数level）を含む packet。"""
    packet = base_packet()
    approval_ids = {"API": "APR-001", "システム": "APR-002"}
    rows = [
        assignment(
            f"ARCH-00{index + 2}",
            TARGET_PAYMENT,
            level,
            "承認済みarchitecture",
            basis_sources=("SRC-001",),
            approval_id=approval_ids[level],
        )
        for index, level in enumerate(levels)
    ]
    packet["assignments"].extend(rows)
    packet["level_priority"].append(
        priority(TARGET_PAYMENT, approved=list(levels), default=["システム"])
    )
    coverage_for(packet)
    return seal(packet)


def base_packet_v2() -> dict:
    return base_packet()


def current_refs_for(packet: dict) -> list[dict]:
    return [
        {
            key: source_row[key]
            for key in (
                "owner",
                "scope",
                "artifact_ref",
                "revision",
                "content_hash",
                *(
                    ("semantic_fingerprint",)
                    if "semantic_fingerprint" in source_row
                    else ()
                ),
            )
        }
        for source_row in packet["sources"]
    ]


def architecture_owner_scope(packet: dict, approvals: list[dict]) -> dict:
    stored_text = canon(packet).decode("utf-8")
    return {
        "target": packet["artifact_ref"],
        "normalized_input": {
            "owner_verification": {
                "stored_content": stored_text,
                "readback": {
                    "owner": OWNER,
                    "scope": packet["scope"],
                    "artifact_ref": packet["artifact_ref"],
                    "content_hash": sha(stored_text),
                },
                "current_source_refs": current_refs_for(packet),
                "approval_evidence": approvals,
            }
        },
    }


def payment_packet_v2(*, levels=("API", "システム")) -> dict:
    return payment_packet(levels=levels)


def evidence_for(packet: dict, *, ids: dict | None = None) -> list[dict]:
    return evidence_v2(packet, ids=ids)


def approval_target(row: dict, packet: dict) -> dict:
    target = {
        key: row[key]
        for key in ASSIGNMENT_APPROVAL_FIELDS
        if key != "qa_requirement_ref"
    }
    artifact_ref, local_id_revision = row["qa_requirement_ref"].split("#", 1)
    local_id, _revision = local_id_revision.split("@", 1)
    target["qa_requirement_identity"] = {
        "artifact_ref": artifact_ref,
        "local_id": local_id,
    }
    source_rows = {source["source_id"]: source for source in packet["sources"]}
    constraints = sorted(
        (
            item
            for item in packet["constraints"]
            if row["assignment_id"] in item["assignment_ids"]
        ),
        key=lambda item: item["constraint_id"],
    )
    source_ids = set(row["source_ids"])
    source_ids.update(
        item["threshold_source_id"]
        for item in constraints
        if item["threshold_source_id"] is not None
    )
    target["basis_sources"] = []
    for source_id in sorted(source_ids):
        source = source_rows[source_id]
        basis_source = {
            key: source[key]
            for key in ("source_id", "role", "owner", "scope", "artifact_ref")
        }
        if "semantic_fingerprint" in source:
            basis_source["semantic_fingerprint"] = source["semantic_fingerprint"]
        else:
            basis_source["revision"] = source["revision"]
            basis_source["content_hash"] = source["content_hash"]
        target["basis_sources"].append(basis_source)
    target["constraints"] = copy.deepcopy(constraints)
    return target


def evidence_v2(packet: dict, *, ids: dict | None = None) -> list[dict]:
    pairs = ids or {"APR-001": ["ARCH-002"], "APR-002": ["ARCH-003"]}
    rows = []
    for approval_id, assignment_ids in pairs.items():
        assignments = [
            row
            for row in packet["assignments"]
            if row["assignment_id"] in assignment_ids
        ]
        rows.append(
            {
                "approval_id": approval_id,
                "artifact_ref": packet["artifact_ref"],
                "scope": packet["scope"],
                "assignment_ids": assignment_ids,
                "approved_assignments": [
                    {
                        "assignment_id": row["assignment_id"],
                        "approved_target": approval_target(row, packet),
                    }
                    for row in assignments
                ],
                "approver": "依頼者",
                "approver_role": None,
                "evidence_ref": f"evidence:{approval_id.lower()}",
                "state": "承認済み",
            }
        )
    return rows


def readback_for(packet: dict, *, stored: str | None = None) -> dict:
    text = stored if stored is not None else canon(packet).decode("utf-8")
    return {
        "owner": OWNER,
        "scope": packet["scope"],
        "artifact_ref": packet["artifact_ref"],
        "content_hash": sha(text),
    }


def current_refs(
    *, skip: set[str] = frozenset(), extra=(), overrides=None
) -> list[dict]:
    rows = []
    for source_row in sources():
        if source_row["source_id"] in skip:
            continue
        row = {
            key: source_row[key]
            for key in ("owner", "scope", "artifact_ref", "revision", "content_hash")
        }
        if "semantic_fingerprint" in source_row:
            row["semantic_fingerprint"] = source_row["semantic_fingerprint"]
        if overrides and source_row["source_id"] in overrides:
            row.update(overrides[source_row["source_id"]])
        rows.append(row)
    rows.extend(extra)
    return rows


def validate_request(packet: dict, **extra) -> dict:
    return {"operation": "validate", "artifact": packet, **extra}


def completion(packet: dict, **extra) -> dict:
    if packet.get("schema") == "test-architecture-v2":
        extra.setdefault("current_source_refs", current_refs_for(packet))
    return {"operation": "completion_check", "artifact": packet, **extra}


def two_requirements_packet() -> dict:
    packet = payment_packet_v2()
    first = packet["sources"][0]
    packet["sources"].append(
        {
            **first,
            "source_id": "SRC-003",
            "local_id": "QAR-002",
            "semantic_fingerprint": sha("second requirement"),
        }
    )
    assignment = packet["assignments"][-1]
    assignment["qa_requirement_ref"] = f"{QA_ART}#QAR-002@{QA_REV}"
    assignment["source_ids"] = ["SRC-003"]
    assignment["basis_source_ids"] = ["SRC-003"]
    coverage_for(packet, (QA_REF, assignment["qa_requirement_ref"]))
    return seal(packet)


def grouped_refs(packet: dict) -> list[dict]:
    first, analysis, second = current_refs_for(packet)
    first.pop("semantic_fingerprint")
    first["requirement_semantic_fingerprints"] = [
        {
            "requirement_id": row["local_id"],
            "semantic_fingerprint": row["semantic_fingerprint"],
        }
        for row in packet["sources"]
        if row["role"] == "qa_requirement"
    ]
    assert all(first[key] == second[key] for key in ("revision", "content_hash"))
    return [first, analysis]


class MultiRequirementTests(unittest.TestCase):
    def impact(self, packet: dict, refs: list[dict]) -> dict:
        return call(
            {"operation": "impact", "artifact": packet, "current_source_refs": refs}
        )

    def test_two_requirements_from_same_qra_validate_and_complete(self) -> None:
        packet = two_requirements_packet()
        refs = grouped_refs(packet)
        validated = call(validate_request(packet))
        self.assertTrue(validated["valid"])
        self.assertEqual(
            validated["assignment_ids"], ["ARCH-001", "ARCH-002", "ARCH-003"]
        )
        self.assertEqual(self.impact(packet, refs)["status"], "current")
        approvals = evidence_for(packet)
        result = call(
            completion(packet, current_source_refs=refs, approval_evidence=approvals)
        )
        self.assertTrue(result["complete"])
        self.assertEqual(result["approved_assignment_ids"], ["ARCH-002", "ARCH-003"])
        scope = architecture_owner_scope(packet, approvals)
        scope["normalized_input"]["owner_verification"]["current_source_refs"] = refs
        self.assertEqual(
            _verify_architecture(scope)["artifact_revision"],
            packet["content_fingerprint"],
        )

    def test_duplicate_requirement_and_conflicting_shared_metadata_are_blocked(
        self,
    ) -> None:
        for field, changed in (
            ("local_id", "QAR-001"),
            ("revision", "qra-other-revision"),
            ("content_hash", sha("other bytes")),
            ("acquisition", "未取得"),
            ("approval_evidence_ref", "evidence:other"),
        ):
            with self.subTest(field=field):
                packet = two_requirements_packet()
                packet["sources"][-1][field] = changed
                result = call(validate_request(seal(packet)))
                self.assertIn("conflicting_source_revision", codes(result))

    def test_non_requirement_rows_cannot_alias(self) -> None:
        packet = base_packet_v2()
        packet["sources"].append({**packet["sources"][1], "source_id": "SRC-003"})
        result = call(validate_request(seal(packet)))
        self.assertIn("conflicting_source_revision", codes(result))

    def test_missing_or_changed_fingerprint_impacts_only_its_requirement(self) -> None:
        packet = two_requirements_packet()
        for change, expected in (("missing", "unknown"), ("change", "stale")):
            with self.subTest(change=change):
                refs = grouped_refs(packet)
                fingerprints = refs[0]["requirement_semantic_fingerprints"]
                if change == "missing":
                    fingerprints.pop(1)
                else:
                    fingerprints[1]["semantic_fingerprint"] = sha("other meaning")
                result = self.impact(packet, refs)
                self.assertEqual(result[f"{expected}_source_ids"], ["SRC-003"])
                self.assertEqual(result["impacted_assignment_ids"], ["ARCH-003"])
                self.assertEqual(
                    result["retained_assignment_ids"], ["ARCH-001", "ARCH-002"]
                )
                self.assertFalse(
                    call(
                        completion(
                            packet,
                            current_source_refs=refs,
                            approval_evidence=evidence_for(packet),
                        )
                    )["complete"]
                )

    def test_artifact_scalar_cannot_stand_in_for_multiple_requirements(self) -> None:
        packet = two_requirements_packet()
        result = self.impact(packet, current_refs_for(packet)[:2])
        self.assertEqual(result["unknown_source_ids"], ["SRC-001", "SRC-003"])
        self.assertNotEqual(result["status"], "current")

    def test_grouped_refs_fail_closed_on_ambiguous_or_malformed_proof(self) -> None:
        packet = two_requirements_packet()
        for variant in ("duplicate", "empty", "bad hash", "scalar and grouped"):
            with self.subTest(variant=variant):
                refs = grouped_refs(packet)
                fingerprints = refs[0]["requirement_semantic_fingerprints"]
                if variant == "duplicate":
                    fingerprints.append(copy.deepcopy(fingerprints[0]))
                elif variant == "empty":
                    fingerprints.clear()
                elif variant == "bad hash":
                    fingerprints[0]["semantic_fingerprint"] = "invalid"
                else:
                    refs[0]["semantic_fingerprint"] = sha("ambiguous")
                self.assertEqual(self.impact(packet, refs)["status"], "unknown")

    def test_revised_packet_reuses_approval_only_for_unchanged_requirement(
        self,
    ) -> None:
        packet = two_requirements_packet()
        approved = evidence_for(packet)
        for source_row in (packet["sources"][0], packet["sources"][2]):
            source_row["revision"] = "qra-r4"
            source_row["content_hash"] = sha("updated master bytes")
        packet["sources"][2]["semantic_fingerprint"] = sha("changed second requirement")
        for row in packet["assignments"]:
            row["qa_requirement_ref"] = row["qa_requirement_ref"].replace(
                f"@{QA_REV}", "@qra-r4"
            )
        coverage_for(packet, (f"{QA_ART}#QAR-001@qra-r4", f"{QA_ART}#QAR-002@qra-r4"))
        seal(packet)
        result = call(
            completion(
                packet,
                current_source_refs=grouped_refs(packet),
                approval_evidence=approved,
            )
        )
        self.assertFalse(result["complete"])
        self.assertEqual(result["approved_assignment_ids"], ["ARCH-002"])
        self.assertEqual(
            [
                issue["subject_id"]
                for issue in result["issues"]
                if issue["code"] == "approval_target_changed"
            ],
            ["ARCH-003"],
        )

    def test_exact_bytes_still_work_without_fingerprints_and_bind_other_dependency(
        self,
    ) -> None:
        packet = two_requirements_packet()
        for source_row in (packet["sources"][0], packet["sources"][2]):
            source_row.pop("semantic_fingerprint")
        row = packet["assignments"][1]
        row["source_ids"].append("SRC-003")
        row["basis_source_ids"].append("SRC-003")
        seal(packet)
        refs = current_refs_for(packet)[:2]
        approved = evidence_for(packet)
        basis = approved[0]["approved_assignments"][0]["approved_target"][
            "basis_sources"
        ]
        basis[-1]["local_id"] = "QAR-002"
        self.assertTrue(
            call(
                completion(packet, current_source_refs=refs, approval_evidence=approved)
            )["complete"]
        )
        basis[-1]["local_id"] = "QAR-001"
        result = call(
            completion(packet, current_source_refs=refs, approval_evidence=approved)
        )
        self.assertEqual(result["approved_assignment_ids"], ["ARCH-003"])
        self.assertIn("approval_target_changed", codes(result))


class ValidateTests(unittest.TestCase):
    def test_valid_base_packet_validates(self) -> None:
        result = call(validate_request(base_packet()))
        self.assertEqual((result["status"], result["valid"]), ("valid", True))

    def test_example_asset_validates_as_draft_and_stays_incomplete(self) -> None:
        packet = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(call(validate_request(packet))["status"], "valid")
        result = call(completion(packet))
        self.assertFalse(result["complete"])
        self.assertIn("approval_missing", codes(result))

    def test_current_example_validates_and_old_schema_is_unsupported(self) -> None:
        current = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(current["schema"], "test-architecture-v2")
        self.assertTrue(call(validate_request(current))["valid"])
        old = copy.deepcopy(current)
        old["schema"] = "test-architecture-v1"
        seal(old)
        result = call(validate_request(old))
        self.assertFalse(result["valid"])
        self.assertIn("artifact_identity_invalid", codes(result))

    def test_specialist_level_uses_reason_and_actual_sources_before_default(
        self,
    ) -> None:
        packet = base_packet_v2()
        row = packet["assignments"][0]
        row.update(
            {
                "level": "API",
                "selection_basis": "QA専門判断",
                "selection_reason": "API契約と応答検証がQA目的に必要",
                "basis_source_ids": ["SRC-002"],
                "source_ids": ["SRC-001", "SRC-002"],
            }
        )
        priority_row = packet["level_priority"][0]
        priority_row.update(
            {
                "specialist_levels": ["API"],
                "specialist_reason": "API契約と応答検証がQA目的に必要",
                "levels": ["API"],
                "decision": "QA専門判断",
            }
        )
        packet = seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["approved_assignment_ids"], [])

    def test_specialist_basis_requires_reason_source_and_matching_assignment(
        self,
    ) -> None:
        valid = base_packet_v2()
        row = valid["assignments"][0]
        row.update(
            {
                "level": "API",
                "selection_basis": "QA専門判断",
                "selection_reason": "API契約を検証する",
                "basis_source_ids": ["SRC-002"],
                "source_ids": ["SRC-001", "SRC-002"],
            }
        )
        valid["level_priority"][0].update(
            {
                "specialist_levels": ["API"],
                "specialist_reason": "API契約を検証する",
                "levels": ["API"],
                "decision": "QA専門判断",
            }
        )
        for mutate in (
            lambda p: p["assignments"][0].update({"selection_reason": None}),
            lambda p: p["assignments"][0].update({"basis_source_ids": []}),
            lambda p: p["level_priority"][0].update({"specialist_reason": None}),
            lambda p: p["assignments"][0].update({"level": "システム"}),
        ):
            with self.subTest(mutate=mutate):
                changed = copy.deepcopy(valid)
                mutate(changed)
                self.assertFalse(call(validate_request(seal(changed)))["valid"])

    def test_missing_required_field_is_rejected(self) -> None:
        packet = base_packet()
        del packet["assignments"][0]["data"]
        result = call(validate_request(seal(packet)))
        self.assertEqual((result["status"], result["valid"]), ("blocked", False))
        self.assertIn("field_schema_invalid", codes(result))

    def test_unknown_level_and_basis_are_rejected(self) -> None:
        for field, value in (("level", "未確定"), ("selection_basis", "推測")):
            with self.subTest(field=field):
                packet = base_packet()
                packet["assignments"][0][field] = value
                result = call(validate_request(seal(packet)))
                self.assertFalse(result["valid"])

    def test_non_qa_source_with_local_id_and_unknown_key_are_rejected(self) -> None:
        packet = base_packet()
        packet["sources"][1]["local_id"] = "QAR-009"
        self.assertFalse(call(validate_request(seal(packet)))["valid"])
        packet = base_packet()
        packet["unexpected"] = "x"
        self.assertFalse(call(validate_request(seal(packet)))["valid"])

    def test_content_fingerprint_mismatch_is_rejected(self) -> None:
        packet = base_packet()
        packet["scope"] = "other-scope"
        result = call(validate_request(packet))
        self.assertIn("content_fingerprint_mismatch", codes(result))

    def test_same_target_multiple_levels_are_kept_as_separate_rows(self) -> None:
        packet = payment_packet()
        self.assertTrue(call(validate_request(packet))["valid"])
        self.assertEqual(
            sorted(
                row["level"]
                for row in packet["assignments"]
                if row["target_ref"] == TARGET_PAYMENT
            ),
            ["API", "システム"],
        )

    def test_collapsing_multi_level_target_is_rejected_against_previous(self) -> None:
        previous = payment_packet()
        collapsed = payment_packet(levels=("API",))
        result = call(validate_request(collapsed, previous_artifact=previous))
        self.assertEqual(result["status"], "blocked")
        self.assertIn("level_collapsed", codes(result))
        self.assertTrue(call(validate_request(collapsed))["valid"])

    def test_level_priority_row_cannot_drop_a_kept_level_inside_packet(self) -> None:
        packet = payment_packet()
        packet["assignments"] = [
            row
            for row in packet["assignments"]
            if row["level"] != "システム" or row["target_ref"] != TARGET_PAYMENT
        ]
        coverage_for(packet)
        self.assertIn(
            "level_priority_mismatch", codes(call(validate_request(seal(packet))))
        )

    def test_default_and_approved_basis_cannot_mix_with_explicit_priority_rules(
        self,
    ) -> None:
        packet = payment_packet()
        for row in packet["level_priority"]:
            if row["target_ref"] == TARGET_PAYMENT:
                row["decision"] = "test-analysis既定値"
        self.assertIn(
            "level_priority_mismatch", codes(call(validate_request(seal(packet))))
        )

    def test_duplicate_assignment_key_is_rejected(self) -> None:
        packet = base_packet()
        duplicate = copy.deepcopy(packet["assignments"][0])
        duplicate["assignment_id"] = "ARCH-002"
        packet["assignments"].append(duplicate)
        coverage_for(packet)
        packet["level_priority"] = [priority(TARGET_CONFIRM, default=["システム"])]
        self.assertIn(
            "duplicate_assignment", codes(call(validate_request(seal(packet))))
        )

    def test_requirement_coverage_must_match_assignments_both_ways(self) -> None:
        packet = base_packet()
        packet["requirement_coverage"][0]["assignment_ids"] = []
        self.assertIn(
            "requirement_coverage_mismatch", codes(call(validate_request(seal(packet))))
        )
        packet = base_packet()
        packet["requirement_coverage"] = []
        self.assertIn(
            "requirement_coverage_missing", codes(call(validate_request(seal(packet))))
        )

    def test_unassigned_requirement_needs_no_assignment_refs(self) -> None:
        packet = base_packet()
        packet["assignments"] = []
        packet["level_priority"] = []
        coverage_for(packet)
        result = call(validate_request(seal(packet)))
        self.assertTrue(result["valid"])
        self.assertIn("requirement_unassigned", codes(call(completion(seal(packet)))))

    def test_approved_source_needs_concrete_evidence_ref(self) -> None:
        for placeholder in ("未設定", "unknown", "-", "失効"):
            with self.subTest(placeholder=placeholder):
                packet = base_packet()
                packet["sources"][0]["approval_evidence_ref"] = placeholder
                self.assertFalse(call(validate_request(seal(packet)))["valid"])

    def test_invalid_qa_requirement_ref_format_is_rejected(self) -> None:
        packet = base_packet()
        packet["assignments"][0]["qa_requirement_ref"] = "QAR-001"
        self.assertFalse(call(validate_request(seal(packet)))["valid"])

    def test_conflict_assignment_cannot_be_confirmed(self) -> None:
        packet = payment_packet(levels=("API",))
        for row in packet["level_priority"]:
            if row["target_ref"] == TARGET_PAYMENT:
                row["explicit_levels"] = ["受入"]
                row.update(
                    priority(TARGET_PAYMENT, explicit=["受入"], approved=["API"])
                )
        for row in packet["assignments"]:
            if row["target_ref"] == TARGET_PAYMENT:
                row["selection_basis"] = "未確定"
                row["disposition"] = "確定"
        packet["assignments"][1]["level"] = "受入"
        coverage_for(packet)
        self.assertFalse(call(validate_request(seal(packet)))["valid"])


class ReadbackTests(unittest.TestCase):
    def test_matching_readback_is_accepted_without_provider_authenticity(self) -> None:
        packet = base_packet()
        result = call(
            {
                "operation": "validate_readback",
                "candidate_artifact": packet,
                "readback": readback_for(packet),
            }
        )
        self.assertEqual(
            (result["status"], result["valid"]), ("readback_matches", True)
        )
        self.assertEqual(
            result["readback_authenticity"], "not_established_by_this_validator"
        )
        self.assertEqual(result["storage_content_sha256"], sha(canon(packet).decode()))
        self.assertEqual(result["candidate_fingerprint"], packet["content_fingerprint"])

    def test_tampered_stored_text_fails_hash(self) -> None:
        packet = base_packet()
        stored = canon(packet).decode("utf-8")
        tampered = stored.replace("staging-orders", "production-orders")
        result = call(
            {
                "operation": "validate_readback",
                "candidate_artifact": packet,
                "readback": readback_for(packet, stored=tampered),
            }
        )
        self.assertFalse(result["valid"])
        self.assertIn("readback_hash_mismatch", codes(result))

    def test_non_canonical_stored_text_is_not_accepted(self) -> None:
        packet = base_packet()
        pretty = json.dumps(packet, ensure_ascii=False, indent=2)
        result = call(
            {
                "operation": "validate_readback",
                "candidate_artifact": packet,
                "readback": readback_for(packet, stored=pretty),
            }
        )
        self.assertIn("readback_hash_mismatch", codes(result))

    def test_readback_uses_current_content_hash_without_storage_revision(self) -> None:
        packet = base_packet()
        base = {
            "operation": "validate_readback",
            "candidate_artifact": packet,
            "readback": readback_for(packet),
        }
        self.assertTrue(call(base)["valid"])
        self.assertFalse(call({**base, "expected_revision": REV})["valid"])

    def test_other_scope_or_artifact_or_owner_is_rejected(self) -> None:
        packet = base_packet()
        for field, value in (
            ("scope", "other-scope"),
            ("artifact_ref", "artifact:other"),
            ("owner", "test-analysis"),
        ):
            with self.subTest(field=field):
                readback = readback_for(packet)
                readback[field] = value
                result = call(
                    {
                        "operation": "validate_readback",
                        "candidate_artifact": packet,
                        "readback": readback,
                    }
                )
                self.assertIn("readback_identity_mismatch", codes(result))

    def test_other_project_artifact_is_not_accepted_for_scope(self) -> None:
        packet = base_packet()
        other = copy.deepcopy(packet)
        other["scope"] = "other-release"
        seal(other)
        result = call(
            {
                "operation": "validate_readback",
                "candidate_artifact": other,
                "readback": readback_for(packet),
            }
        )
        self.assertIn("readback_identity_mismatch", codes(result))


class ImpactTests(unittest.TestCase):
    def impact(self, packet: dict, refs) -> dict:
        request = {"operation": "impact", "artifact": packet}
        if refs is not None:
            request["current_source_refs"] = refs
        return call(request)

    def test_all_sources_current_is_current(self) -> None:
        result = self.impact(base_packet(), current_refs())
        self.assertEqual((result["status"], result["valid"]), ("current", True))

    def test_unrelated_extra_source_change_keeps_current(self) -> None:
        extra = [
            {
                "owner": "other",
                "scope": "x",
                "artifact_ref": "artifact:x",
                "revision": "r1",
                "content_hash": sha("x"),
            }
        ]
        self.assertEqual(
            self.impact(base_packet(), current_refs(extra=extra))["status"], "current"
        )

    def test_changed_test_analysis_source_impacts_only_dependent_assignments(
        self,
    ) -> None:
        packet = payment_packet()
        overrides = {"SRC-002": {"revision": "ta-r3", "content_hash": sha("ta-new")}}
        result = self.impact(packet, current_refs(overrides=overrides))
        self.assertEqual((result["status"], result["valid"]), ("incomplete", True))
        self.assertEqual(result["stale_source_ids"], ["SRC-002"])
        self.assertEqual(result["impacted_assignment_ids"], ["ARCH-001"])
        self.assertEqual(result["retained_assignment_ids"], ["ARCH-002", "ARCH-003"])
        self.assertIn(
            {"kind": "TC", "ref": "artifact:tc-orders-r1#TC-001@tc-r1"},
            result["reconfirm_refs"],
        )

    def test_missing_source_is_unknown_and_fails_closed(self) -> None:
        result = self.impact(payment_packet(), current_refs(skip={"SRC-002"}))
        self.assertEqual(result["unknown_source_ids"], ["SRC-002"])
        self.assertEqual(result["impacted_assignment_ids"], ["ARCH-001"])
        self.assertNotEqual(result["status"], "current")

    def test_empty_or_missing_or_invalid_current_refs_are_unknown(self) -> None:
        empty = self.impact(base_packet(), [])
        self.assertEqual(empty["unknown_source_ids"], ["SRC-001", "SRC-002"])
        self.assertNotEqual(empty["status"], "current")
        missing = self.impact(base_packet(), None)
        self.assertEqual((missing["status"], missing["valid"]), ("unknown", False))
        invalid = self.impact(base_packet(), "not-a-list")
        self.assertEqual((invalid["status"], invalid["valid"]), ("unknown", False))

    def test_upstream_qa_requirement_stale_impacts_its_dependents(self) -> None:
        packet = payment_packet()
        overrides = {"SRC-001": {"revision": "qra-r4", "content_hash": sha("qra-new")}}
        result = self.impact(packet, current_refs(overrides=overrides))
        self.assertEqual(
            result["impacted_assignment_ids"], ["ARCH-001", "ARCH-002", "ARCH-003"]
        )
        self.assertEqual(result["retained_assignment_ids"], [])

    def test_unapproved_upstream_qa_does_not_confirm_dependents(self) -> None:
        packet = base_packet()
        packet["sources"][0]["approval_state"] = "未承認"
        packet["sources"][0]["approval_evidence_ref"] = None
        seal(packet)
        result = self.impact(packet, current_refs())
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["unconfirmed_assignment_ids"], ["ARCH-001"])

    def test_unacquired_source_is_not_confirmed(self) -> None:
        packet = base_packet()
        packet["sources"][1]["acquisition"] = "未取得"
        seal(packet)
        result = self.impact(packet, current_refs())
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["unconfirmed_assignment_ids"], ["ARCH-001"])

    def test_v2_semantic_source_change_is_stale_and_missing_semantics_is_unknown(
        self,
    ) -> None:
        packet = base_packet_v2()
        changed = current_refs_for(packet)
        changed[0]["semantic_fingerprint"] = sha("new current meaning")
        result = self.impact(packet, changed)
        self.assertEqual(result["stale_source_ids"], ["SRC-001"])
        self.assertEqual(result["impacted_assignment_ids"], ["ARCH-001"])

        unknown = current_refs_for(packet)
        unknown[0].pop("semantic_fingerprint")
        result = self.impact(packet, unknown)
        self.assertEqual(result["unknown_source_ids"], ["SRC-001"])
        self.assertNotEqual(result["status"], "current")

    def test_changed_constraint_threshold_source_impacts_all_linked_assignments(
        self,
    ) -> None:
        packet = payment_packet_v2()
        threshold = source(
            "SRC-003",
            "formal_design",
            "performance-owner",
            "artifact:latency-target",
            "latency-r1",
            "p95 < 300ms",
        )
        threshold["semantic_fingerprint"] = sha("p95 < 300ms")
        packet["sources"].append(threshold)
        packet["constraints"] = [
            {
                "constraint_id": "CON-001",
                "target_ref": TARGET_PAYMENT,
                "quality_attribute": "response time",
                "assignment_ids": ["ARCH-002", "ARCH-003"],
                "measurement_method": "p95 latency",
                "threshold_source_id": "SRC-003",
                "environment_data": "staging / representative data",
                "readiness": "準備済み",
                "remaining_constraint": "regional network variance",
            }
        ]
        seal(packet)
        refs = current_refs_for(packet)
        refs[-1]["semantic_fingerprint"] = sha("p95 < 250ms")
        result = self.impact(packet, refs)
        self.assertEqual(result["stale_source_ids"], ["SRC-003"])
        self.assertEqual(result["impacted_assignment_ids"], ["ARCH-002", "ARCH-003"])


class CompletionTests(unittest.TestCase):
    def test_base_packet_is_complete(self) -> None:
        result = call(completion(base_packet()))
        self.assertEqual((result["status"], result["complete"]), ("complete", True))
        self.assertEqual(
            result["approval_authenticity"], "not_established_by_this_validator"
        )

    def test_bound_approval_completes_approved_assignments(self) -> None:
        packet = payment_packet()
        result = call(completion(packet, approval_evidence=evidence_for(packet)))
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["approved_assignment_ids"], ["ARCH-002", "ARCH-003"])
        self.assertEqual(
            result["approval_authenticity"], "not_established_by_this_validator"
        )

    def test_v2_approval_is_targeted_to_meaning_not_the_whole_packet_hash(self) -> None:
        packet = payment_packet_v2()
        evidence = evidence_v2(packet)
        unrelated_change = copy.deepcopy(packet)
        unrelated_change["assignments"][0]["measurement"] = "注文受付状態を観測"
        seal(unrelated_change)
        result = call(completion(unrelated_change, approval_evidence=evidence))
        self.assertTrue(result["complete"], result)

        approved_change = copy.deepcopy(packet)
        approved_change["assignments"][1]["method"] = "contract test"
        seal(approved_change)
        result = call(completion(approved_change, approval_evidence=evidence))
        self.assertFalse(result["complete"])
        self.assertIn("approval_target_changed", codes(result))

    def test_v2_source_revision_and_byte_hash_change_keep_meaning_bound_approval(
        self,
    ) -> None:
        packet = payment_packet_v2()
        evidence = evidence_v2(packet)
        for row in packet["sources"]:
            row["revision"] = f"{row['revision']}-display-update"
            row["content_hash"] = sha(f"display:{row['source_id']}")
        packet["sources"][0]["revision"] = "qra-r4-display"
        for row in packet["assignments"]:
            artifact_ref, local_id_revision = row["qa_requirement_ref"].split("#", 1)
            local_id, _ = local_id_revision.split("@", 1)
            row["qa_requirement_ref"] = f"{artifact_ref}#{local_id}@qra-r4-display"
        for row in packet["requirement_coverage"]:
            artifact_ref, local_id_revision = row["qa_requirement_ref"].split("#", 1)
            local_id, _ = local_id_revision.split("@", 1)
            row["qa_requirement_ref"] = f"{artifact_ref}#{local_id}@qra-r4-display"
        seal(packet)
        result = call(completion(packet, approval_evidence=evidence))
        self.assertTrue(result["complete"], result)

    def test_v2_meaningful_basis_source_change_invalidates_old_approval(self) -> None:
        packet = payment_packet_v2()
        evidence = evidence_v2(packet)
        packet["sources"][0]["semantic_fingerprint"] = sha(
            "changed requirement meaning"
        )
        seal(packet)
        result = call(completion(packet, approval_evidence=evidence))
        self.assertFalse(result["complete"], result)
        self.assertIn("approval_target_changed", codes(result))

    def test_v2_fresh_owner_semantics_are_required_for_approved_completion(
        self,
    ) -> None:
        packet = payment_packet_v2()
        evidence = evidence_v2(packet)
        changed_refs = current_refs_for(packet)
        changed_refs[0]["semantic_fingerprint"] = sha(
            "owner output: changed QAR meaning"
        )
        result = call(
            completion(
                packet,
                approval_evidence=evidence,
                current_source_refs=changed_refs,
            )
        )
        self.assertFalse(result["complete"], result)
        self.assertIn("source_semantic_stale", codes(result))

    def test_v2_approved_completion_without_current_source_refs_fails_closed(
        self,
    ) -> None:
        packet = payment_packet_v2()
        result = call(
            {
                "operation": "completion_check",
                "artifact": packet,
                "approval_evidence": evidence_v2(packet),
            }
        )
        self.assertFalse(result["complete"], result)
        self.assertIn("approval_basis_unverifiable", codes(result))

    def test_v2_owner_semantics_cannot_hide_behind_new_transport_revision(self) -> None:
        packet = payment_packet_v2()
        evidence = evidence_v2(packet)
        refs = current_refs_for(packet)
        refs[0]["revision"] = "qra-r4"
        refs[0]["content_hash"] = sha("updated QRA bytes")
        refs[0]["semantic_fingerprint"] = sha("owner output: changed QAR meaning")
        result = call(
            completion(
                packet,
                approval_evidence=evidence,
                current_source_refs=refs,
            )
        )
        self.assertFalse(result["complete"], result)
        self.assertIn("approval_basis_unverifiable", codes(result))

    def test_v2_related_shared_constraint_change_invalidates_each_dependent_approval(
        self,
    ) -> None:
        packet = payment_packet_v2()
        packet["constraints"] = [
            {
                "constraint_id": "CON-001",
                "target_ref": TARGET_PAYMENT,
                "quality_attribute": "response time",
                "assignment_ids": ["ARCH-002", "ARCH-003"],
                "measurement_method": "p95 latency",
                "threshold_source_id": "SRC-002",
                "environment_data": "staging / representative data",
                "readiness": "準備済み",
                "remaining_constraint": "regional network variance",
            }
        ]
        seal(packet)
        evidence = evidence_v2(packet)
        packet["constraints"][0]["environment_data"] = (
            "production-like / synthetic data"
        )
        seal(packet)
        result = call(completion(packet, approval_evidence=evidence))
        self.assertFalse(result["complete"], result)
        self.assertEqual(
            [
                issue["subject_id"]
                for issue in result["issues"]
                if issue["code"] == "approval_target_changed"
            ],
            ["ARCH-002", "ARCH-003"],
        )

    def test_old_approval_evidence_is_rejected(self) -> None:
        packet = payment_packet_v2()
        evidence = evidence_v2(packet)
        legacy = copy.deepcopy(evidence)
        for row in legacy:
            row.pop("approved_assignments")
            row["content_fingerprint"] = packet["content_fingerprint"]
            row["revision"] = REV
        result = call(completion(packet, approval_evidence=legacy))
        self.assertFalse(result["complete"], result)
        self.assertIn("field_schema_invalid", codes(result))

    def test_v2_source_without_owner_fingerprint_binds_exact_source_bytes(self) -> None:
        packet = payment_packet_v2()
        packet["sources"][0].pop("semantic_fingerprint")
        seal(packet)
        evidence = evidence_v2(packet)
        result = call(completion(packet, approval_evidence=evidence))
        self.assertTrue(result["complete"], result)

        changed = copy.deepcopy(packet)
        changed["sources"][0]["revision"] = "qra-r4"
        changed["sources"][0]["content_hash"] = sha("updated QRA bytes")
        for row in changed["assignments"]:
            artifact_ref, local_id_revision = row["qa_requirement_ref"].split("#", 1)
            local_id, _revision = local_id_revision.split("@", 1)
            row["qa_requirement_ref"] = f"{artifact_ref}#{local_id}@qra-r4"
        for row in changed["requirement_coverage"]:
            artifact_ref, local_id_revision = row["qa_requirement_ref"].split("#", 1)
            local_id, _revision = local_id_revision.split("@", 1)
            row["qa_requirement_ref"] = f"{artifact_ref}#{local_id}@qra-r4"
        seal(changed)
        result = call(completion(changed, approval_evidence=evidence))
        self.assertFalse(result["complete"], result)
        self.assertIn("approval_target_changed", codes(result))

    def test_v2_missing_current_meaning_fingerprint_does_not_reuse_approval(
        self,
    ) -> None:
        packet = payment_packet_v2()
        evidence = evidence_v2(packet)
        current_refs = current_refs_for(packet)
        current_refs[0].pop("semantic_fingerprint")
        result = call(
            completion(
                packet,
                approval_evidence=evidence,
                current_source_refs=current_refs,
            )
        )
        self.assertFalse(result["complete"], result)
        self.assertIn("approval_basis_unverifiable", codes(result))

    def test_v2_owner_verifier_and_completion_check_agree_on_basis_changes(
        self,
    ) -> None:
        packet = payment_packet_v2()
        evidence = evidence_v2(packet)
        _verify_architecture(architecture_owner_scope(packet, evidence))

        display_update = copy.deepcopy(packet)
        for row in display_update["sources"]:
            row["revision"] = f"{row['revision']}-display-update"
            row["content_hash"] = sha(f"display:{row['source_id']}")
        display_update["sources"][0]["revision"] = "qra-r4-display"
        for row in display_update["assignments"]:
            artifact_ref, local_id_revision = row["qa_requirement_ref"].split("#", 1)
            local_id, _ = local_id_revision.split("@", 1)
            row["qa_requirement_ref"] = f"{artifact_ref}#{local_id}@qra-r4-display"
        for row in display_update["requirement_coverage"]:
            artifact_ref, local_id_revision = row["qa_requirement_ref"].split("#", 1)
            local_id, _ = local_id_revision.split("@", 1)
            row["qa_requirement_ref"] = f"{artifact_ref}#{local_id}@qra-r4-display"
        seal(display_update)
        _verify_architecture(architecture_owner_scope(display_update, evidence))

        changed_meaning = copy.deepcopy(display_update)
        changed_meaning["sources"][0]["semantic_fingerprint"] = sha(
            "requirement meaning changed"
        )
        seal(changed_meaning)
        with self.assertRaises(VerificationFailed) as raised:
            _verify_architecture(architecture_owner_scope(changed_meaning, evidence))
        self.assertEqual(raised.exception.reason, "approval_not_satisfied")

    def test_v2_requires_requester_and_response_ref_but_not_role(self) -> None:
        packet = payment_packet_v2()
        evidence = evidence_v2(packet)
        self.assertIsNone(evidence[0]["approver_role"])
        self.assertTrue(
            call(completion(packet, approval_evidence=evidence))["complete"]
        )
        for field in ("approver", "evidence_ref"):
            broken = copy.deepcopy(evidence)
            broken[0][field] = "未設定"
            result = call(completion(packet, approval_evidence=broken))
            self.assertFalse(result["complete"])
            self.assertIn("approval_identity_missing", codes(result))

    def test_v2_explicit_level_outside_default_needs_no_extra_approval(self) -> None:
        packet = base_packet_v2()
        row = packet["assignments"][0]
        row.update(
            {
                "level": "API",
                "selection_basis": "明示指定",
                "basis_source_ids": ["SRC-001"],
                "source_ids": ["SRC-001"],
            }
        )
        packet["level_priority"][0].update(
            {
                "explicit_levels": ["API"],
                "levels": ["API"],
                "decision": "明示指定",
            }
        )
        packet = seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertTrue(result["complete"], result)
        self.assertNotIn("approval_missing", codes(result))

    def test_approval_missing_or_unapproved_or_expired_is_incomplete(self) -> None:
        packet = payment_packet()
        self.assertIn("approval_missing", codes(call(completion(packet))))
        for state in ("未承認", "失効", "未設定"):
            with self.subTest(state=state):
                evidence = evidence_for(packet)
                evidence[0]["state"] = state
                result = call(completion(packet, approval_evidence=evidence))
                self.assertFalse(result["complete"])
                self.assertIn("approval_not_approved", codes(result))

    def test_missing_approver_identity_is_incomplete(self) -> None:
        packet = payment_packet()
        for field in ("approver", "evidence_ref"):
            with self.subTest(field=field):
                evidence = evidence_for(packet)
                evidence[0][field] = "未設定"
                result = call(completion(packet, approval_evidence=evidence))
                self.assertIn("approval_identity_missing", codes(result))

    def test_approval_for_changed_assignment_meaning_is_not_reused(self) -> None:
        packet = payment_packet()
        evidence = evidence_for(packet)
        changed = copy.deepcopy(packet)
        changed["assignments"][1]["measurement"] = "注文決済の観測を追加"
        seal(changed)
        result = call(completion(changed, approval_evidence=evidence))
        self.assertIn("approval_target_changed", codes(result))

    def test_approval_for_other_artifact_or_scope_is_rejected(self) -> None:
        packet = payment_packet()
        for field, value in (
            ("artifact_ref", "artifact:other"),
            ("scope", "other-scope"),
        ):
            with self.subTest(field=field):
                evidence = evidence_for(packet)
                evidence[0][field] = value
                result = call(completion(packet, approval_evidence=evidence))
                self.assertIn("approval_identity_mismatch", codes(result))

    def test_approval_for_another_assignment_is_not_reused(self) -> None:
        packet = payment_packet()
        evidence = evidence_for(packet)
        # APR-001 covers ARCH-002 only; ARCH-003 must not be borrowed onto it.
        packet["assignments"][2]["approval_id"] = "APR-001"
        seal(packet)
        result = call(completion(packet, approval_evidence=evidence))
        self.assertIn("approval_assignment_mismatch", codes(result))

    def test_explicit_choice_outside_default_does_not_need_extra_approval(
        self,
    ) -> None:
        packet = payment_packet()
        for row in packet["assignments"]:
            if row["target_ref"] == TARGET_PAYMENT:
                row["selection_basis"] = "明示指定"
                row["approval_id"] = None
        packet["level_priority"][1] = priority(
            TARGET_PAYMENT, explicit=["API", "システム"], default=["システム"]
        )
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertTrue(result["complete"])
        self.assertNotIn("approval_missing", codes(result))

    def test_approved_basis_without_approval_id_is_invalid(self) -> None:
        packet = payment_packet()
        packet["assignments"][1]["approval_id"] = None
        self.assertIn(
            "approval_reference_missing", codes(call(validate_request(seal(packet))))
        )

    def test_blocked_assignment_or_open_item_keeps_packet_incomplete(self) -> None:
        packet = base_packet()
        packet["assignments"][0]["disposition"] = "blocked"
        packet["assignments"][0]["exclusion_reason"] = None
        seal(packet)
        result = call(completion(packet))
        self.assertFalse(result["complete"])
        self.assertIn("assignment_blocked", codes(result))
        packet = base_packet()
        packet["open_items"] = [
            {
                "open_item_id": "OPEN-001",
                "subject_ref": TARGET_CONFIRM,
                "owner": "test-architecture-design",
                "state": "未解決",
                "resume_condition": "環境確定",
                "exclusion_reason": None,
            }
        ]
        result = call(completion(seal(packet)))
        self.assertIn("open_item_unresolved", codes(result))

    def test_unready_environment_or_placeholder_keeps_confirmed_incomplete(
        self,
    ) -> None:
        packet = base_packet()
        packet["assignments"][0]["readiness"] = "未確定"
        self.assertIn("readiness_not_ready", codes(call(completion(seal(packet)))))
        packet = base_packet()
        packet["assignments"][0]["data"] = "未確定"
        self.assertIn("placeholder_value", codes(call(completion(seal(packet)))))

    def test_unapproved_draft_is_separated_and_not_confirmed(self) -> None:
        # 承認済みarchitectureのAPI levelは、確定割当（ARCH-002）が無い限り決定を裏付けない。
        packet = payment_packet()
        packet["assignments"][1]["disposition"] = "未承認案"
        seal(packet)
        result = call(
            completion(
                packet,
                approval_evidence=evidence_for(packet, ids={"APR-002": ["ARCH-003"]}),
            )
        )
        self.assertFalse(result["complete"], result)
        self.assertIn("level_unconfirmed", codes(result))
        self.assertEqual(
            [
                issue["subject_id"]
                for issue in result["issues"]
                if issue["code"] == "level_unconfirmed"
            ],
            [TARGET_PAYMENT],
        )
        self.assertNotIn("ARCH-002", result["confirmed_assignment_ids"])
        self.assertIn("ARCH-002", result["unapproved_assignment_ids"])

    def test_qa_requirement_with_only_unapproved_drafts_is_not_complete(self) -> None:
        # B-1: coverage は「割当済み」だが、対応する割当が全て未承認案の要求は完了しない。
        packet = base_packet()
        packet["assignments"][0]["disposition"] = "未承認案"
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertFalse(result["complete"], result)
        self.assertIn("requirement_unconfirmed", codes(result))
        self.assertEqual(result["confirmed_assignment_ids"], [])
        self.assertEqual(result["unapproved_assignment_ids"], ["ARCH-001"])
        subjects = [
            issue["subject_id"]
            for issue in result["issues"]
            if issue["code"] == "requirement_unconfirmed"
        ]
        self.assertEqual(subjects, [QA_REF])

    def test_approved_requirement_with_only_unapproved_drafts_is_not_complete(
        self,
    ) -> None:
        packet = payment_packet()
        for row in packet["assignments"]:
            row["disposition"] = "未承認案"
        seal(packet)
        result = call(
            completion(
                packet,
                approval_evidence=evidence_for(packet),
            )
        )
        self.assertFalse(result["complete"], result)
        self.assertIn("requirement_unconfirmed", codes(result))
        self.assertEqual(result["confirmed_assignment_ids"], [])

    def test_confirmed_requirement_with_unrelated_extra_draft_stays_complete(
        self,
    ) -> None:
        # B-2: 決定済みlevelに確定割当があり、同じlevelの別方式の追加案だけが未承認。
        packet = base_packet()
        extra = assignment(
            "ARCH-002",
            TARGET_CONFIRM,
            "システム",
            "test-analysis既定値",
            disposition="未承認案",
        )
        extra["method"] = "手動実行"
        packet["assignments"].append(extra)
        coverage_for(packet)
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["confirmed_assignment_ids"], ["ARCH-001"])
        self.assertEqual(result["unapproved_assignment_ids"], ["ARCH-002"])

    def test_other_scope_draft_does_not_block_current_scope(self) -> None:
        # B-3: 完了対象は確定済み。別scopeの要求に紐づく未承認案は現scopeを止めない。
        packet = base_packet()
        other_source = source(
            "SRC-003",
            "qa_requirement",
            "test-requirements-analysis",
            "artifact:qra-other-r1",
            "qra-other-r1",
            "other-content",
            approval="承認済み",
            evidence="evidence:qra-other-approval",
            local_id="QAR-009",
        )
        other_source["scope"] = "other-scope"
        other_ref = "artifact:qra-other-r1#QAR-009@qra-other-r1"
        draft = assignment(
            "ARCH-002",
            TARGET_PAYMENT,
            "API",
            "test-analysis既定値",
            disposition="未承認案",
        )
        draft["qa_requirement_ref"] = other_ref
        draft["source_ids"] = ["SRC-003", "SRC-002"]
        packet["sources"].append(other_source)
        packet["assignments"].append(draft)
        packet["level_priority"].append(priority(TARGET_PAYMENT, default=["API"]))
        packet["requirement_coverage"].append(
            {
                "qa_requirement_ref": other_ref,
                "coverage": "割当済み",
                "assignment_ids": ["ARCH-002"],
                "exclusion_reason": None,
            }
        )
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["confirmed_assignment_ids"], ["ARCH-001"])
        self.assertEqual(result["unapproved_assignment_ids"], ["ARCH-002"])

    def test_explicit_level_only_as_unapproved_draft_keeps_range_incomplete(
        self,
    ) -> None:
        # 明示指定された必須levelが未承認案だけなら、そのtargetの範囲は完了しない。
        packet = base_packet()
        packet["assignments"] += [
            assignment(
                "ARCH-002", TARGET_PAYMENT, "API", "明示指定", disposition="未承認案"
            ),
            assignment("ARCH-003", TARGET_PAYMENT, "システム", "明示指定"),
        ]
        packet["level_priority"].append(
            priority(TARGET_PAYMENT, explicit=["API", "システム"], default=["システム"])
        )
        coverage_for(packet)
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertFalse(result["complete"], result)
        self.assertIn("level_unconfirmed", codes(result))
        self.assertEqual(result["confirmed_assignment_ids"], ["ARCH-001", "ARCH-003"])
        subjects = [
            issue["subject_id"]
            for issue in result["issues"]
            if issue["code"] == "level_unconfirmed"
        ]
        self.assertEqual(subjects, [TARGET_PAYMENT])

    def test_explicit_levels_all_confirmed_keep_each_level(self) -> None:
        packet = base_packet()
        packet["assignments"] += [
            assignment(
                "ARCH-002",
                TARGET_PAYMENT,
                "API",
                "明示指定",
                approval_id="APR-001",
            ),
            assignment("ARCH-003", TARGET_PAYMENT, "システム", "明示指定"),
        ]
        packet["level_priority"].append(
            priority(TARGET_PAYMENT, explicit=["API", "システム"], default=["システム"])
        )
        coverage_for(packet)
        seal(packet)
        result = call(
            completion(
                packet,
                approval_evidence=evidence_for(packet, ids={"APR-001": ["ARCH-002"]}),
            )
        )
        self.assertTrue(result["complete"], result)
        self.assertEqual(
            result["confirmed_assignment_ids"], ["ARCH-001", "ARCH-002", "ARCH-003"]
        )

    def test_unassigned_requirement_is_not_complete(self) -> None:
        packet = base_packet()
        packet["assignments"] = []
        packet["level_priority"] = []
        coverage_for(packet)
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertFalse(result["complete"], result)
        self.assertIn("requirement_unassigned", codes(result))
        self.assertNotIn("requirement_unconfirmed", codes(result))

    def test_assigned_requirement_with_only_excluded_assignment_is_not_complete(
        self,
    ) -> None:
        packet = base_packet()
        packet["assignments"][0]["disposition"] = "対象外"
        packet["assignments"][0]["exclusion_reason"] = "対象外理由"
        seal(packet)
        result = call(completion(packet))
        self.assertFalse(result["complete"], result)
        self.assertIn("requirement_unconfirmed", codes(result))
        self.assertEqual(result["confirmed_assignment_ids"], [])

    def test_requirement_excluded_by_coverage_does_not_block_confirmed_scope(
        self,
    ) -> None:
        # coverage「対象外」は除外根拠（exclusion_reason）付きの既存契約に従い、完了を阻まない。
        packet = base_packet()
        excluded_source = source(
            "SRC-003",
            "qa_requirement",
            "test-requirements-analysis",
            "artifact:qra-excluded-r1",
            "qra-excluded-r1",
            "excluded-content",
            approval="承認済み",
            evidence="evidence:qra-excluded-approval",
            local_id="QAR-002",
        )
        excluded_ref = "artifact:qra-excluded-r1#QAR-002@qra-excluded-r1"
        packet["sources"].append(excluded_source)
        packet["requirement_coverage"].append(
            {
                "qa_requirement_ref": excluded_ref,
                "coverage": "対象外",
                "assignment_ids": [],
                "exclusion_reason": "今回のリリース範囲外",
            }
        )
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["confirmed_assignment_ids"], ["ARCH-001"])

    def test_approved_level_change_draft_beside_confirmed_level_stays_complete(
        self,
    ) -> None:
        # 承認済みlevelに既存の確定割当（承認証拠つき）があり、同levelの変更案だけが未承認。
        packet = payment_packet()
        change = assignment(
            "ARCH-004",
            TARGET_PAYMENT,
            "API",
            "承認済みarchitecture",
            basis_sources=("SRC-001",),
            approval_id="APR-003",
            disposition="未承認案",
        )
        change["method"] = "手動実行"
        packet["assignments"].append(change)
        coverage_for(packet)
        seal(packet)
        evidence = evidence_for(packet)
        result = call(completion(packet, approval_evidence=evidence))
        self.assertTrue(result["complete"], result)
        self.assertEqual(
            result["confirmed_assignment_ids"], ["ARCH-001", "ARCH-002", "ARCH-003"]
        )
        self.assertEqual(result["unapproved_assignment_ids"], ["ARCH-004"])

    def test_default_level_only_as_unapproved_draft_is_not_complete(self) -> None:
        # 既定値を採用したlevelが未承認案だけなら、そのtargetの範囲は完了しない。
        packet = base_packet()
        packet["assignments"][0]["disposition"] = "未承認案"
        packet["assignments"].append(
            assignment("ARCH-002", TARGET_PAYMENT, "API", "test-analysis既定値")
        )
        packet["level_priority"].append(priority(TARGET_PAYMENT, default=["API"]))
        coverage_for(packet)
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertFalse(result["complete"], result)
        self.assertNotIn("requirement_unconfirmed", codes(result))
        subjects = [
            issue["subject_id"]
            for issue in result["issues"]
            if issue["code"] == "level_unconfirmed"
        ]
        self.assertEqual(subjects, [TARGET_CONFIRM])

    def test_other_scope_confirmed_assignment_does_not_satisfy_current_level(
        self,
    ) -> None:
        # F3: 別scopeの確定割当が、同targetの現scopeの決定済みlevelを満たしてはならない。
        packet = base_packet()
        other_source = source(
            "SRC-003",
            "qa_requirement",
            "test-requirements-analysis",
            "artifact:qra-other-r1",
            "qra-other-r1",
            "other-content",
            approval="承認済み",
            evidence="evidence:qra-other-approval",
            local_id="QAR-009",
        )
        other_source["scope"] = "other-scope"
        other_ref = "artifact:qra-other-r1#QAR-009@qra-other-r1"
        in_scope_draft = assignment(
            "ARCH-002",
            TARGET_PAYMENT,
            "API",
            "test-analysis既定値",
            disposition="未承認案",
        )
        other_confirmed = assignment(
            "ARCH-003", TARGET_PAYMENT, "API", "test-analysis既定値"
        )
        other_confirmed["method"] = "手動実行"
        other_confirmed["qa_requirement_ref"] = other_ref
        other_confirmed["source_ids"] = ["SRC-003", "SRC-002"]
        packet["sources"].append(other_source)
        packet["assignments"] += [in_scope_draft, other_confirmed]
        packet["level_priority"].append(priority(TARGET_PAYMENT, default=["API"]))
        packet["requirement_coverage"][0]["assignment_ids"] = ["ARCH-001", "ARCH-002"]
        packet["requirement_coverage"].append(
            {
                "qa_requirement_ref": other_ref,
                "coverage": "割当済み",
                "assignment_ids": ["ARCH-003"],
                "exclusion_reason": None,
            }
        )
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertFalse(result["complete"], result)
        self.assertIn("level_unconfirmed", codes(result))
        self.assertNotIn("requirement_unconfirmed", codes(result))

    def test_approver_placeholder_variants_are_not_identity(self) -> None:
        # F2: 状態語・書式文字・全角・大文字小文字の揺れは承認者として採用しない。
        for approver in (
            "承認済み",
            "承\u200b認済み",
            "ｕｎｋｎｏｗｎ",
            "Approved",
            "  APPROVED  ",
        ):
            with self.subTest(approver=approver):
                packet = payment_packet()
                evidence = evidence_for(packet)
                evidence[0]["approver"] = approver
                result = call(completion(packet, approval_evidence=evidence))
                self.assertFalse(result["complete"], result)
                self.assertIn("approval_identity_missing", codes(result))

    def test_level_conflict_is_unresolved_and_not_confirmed(self) -> None:
        packet = base_packet()
        packet["assignments"] = [
            assignment("ARCH-001", TARGET_CONFIRM, "システム", "test-analysis既定値"),
            assignment(
                "ARCH-002",
                TARGET_PAYMENT,
                "API",
                "未確定",
                basis_sources=("SRC-001",),
                disposition="未承認案",
            ),
            assignment(
                "ARCH-003",
                TARGET_PAYMENT,
                "システム",
                "未確定",
                basis_sources=("SRC-001",),
                disposition="未承認案",
            ),
        ]
        packet["level_priority"].append(
            priority(
                TARGET_PAYMENT,
                explicit=["API"],
                approved=["システム"],
                default=[],
                conflict="明示指定と承認済みの差を判断元へ戻す",
            )
        )
        coverage_for(packet)
        seal(packet)
        self.assertTrue(call(validate_request(packet))["valid"])
        result = call(completion(packet))
        self.assertFalse(result["complete"])
        self.assertIn("level_unresolved", codes(result))
        self.assertEqual(result["confirmed_assignment_ids"], ["ARCH-001"])
        self.assertEqual(result["unapproved_assignment_ids"], ["ARCH-002", "ARCH-003"])

    def test_confirmed_assignment_for_conflict_is_rejected(self) -> None:
        packet = base_packet()
        packet["assignments"].append(
            assignment(
                "ARCH-002", TARGET_PAYMENT, "API", "未確定", basis_sources=("SRC-001",)
            )
        )
        packet["level_priority"].append(
            priority(
                TARGET_PAYMENT,
                explicit=["API"],
                approved=["システム"],
                conflict="判断元へ戻す",
            )
        )
        coverage_for(packet)
        self.assertFalse(call(validate_request(seal(packet)))["valid"])

    def test_upstream_unapproved_blocks_completion(self) -> None:
        packet = base_packet()
        packet["sources"][0]["approval_state"] = "未承認"
        packet["sources"][0]["approval_evidence_ref"] = None
        self.assertIn("upstream_not_approved", codes(call(completion(seal(packet)))))

    def test_completion_with_invalid_packet_is_incomplete_not_success(self) -> None:
        packet = base_packet()
        packet["assignments"][0]["selection_basis"] = "推測"
        result = call(completion(packet))
        self.assertEqual((result["valid"], result["complete"]), (False, False))


class FailClosedTests(unittest.TestCase):
    def assert_blocked(self, raw: bytes, code: str | None = None) -> dict:
        returncode, out, err = run_raw(raw)
        self.assertEqual((returncode, err), (0, b""))
        result = json.loads(out)
        self.assertEqual((result["valid"], result["status"]), (False, "blocked"))
        if code is not None:
            self.assertIn(code, codes(result))
        return result

    def test_invalid_json_and_nul_are_rejected(self) -> None:
        self.assert_blocked(b"{not json", "invalid_json")
        self.assert_blocked(
            b'{"operation":"validate","artifact":{"a":"x\x00y"}}', "invalid_json"
        )
        packet = base_packet()
        packet["scope"] = "a\u0000b"
        raw = json.dumps({"operation": "validate", "artifact": packet}).encode()
        self.assert_blocked(raw)

    def test_duplicate_key_and_nonfinite_numbers_are_rejected(self) -> None:
        self.assert_blocked(
            b'{"operation":"validate","operation":"validate","artifact":{}}',
            "duplicate_json_key",
        )
        self.assert_blocked(
            b'{"operation":"validate","artifact":{"x":NaN}}', "invalid_json_constant"
        )

    def test_oversized_input_is_rejected(self) -> None:
        raw = b"{" + b" " * (16 * 1024 * 1024) + b"}"
        self.assert_blocked(raw, "limit_exceeded")

    def test_row_limit_is_enforced(self) -> None:
        packet = base_packet()
        packet["open_items"] = [{}] * 501
        self.assert_blocked(
            json.dumps({"operation": "validate", "artifact": seal(packet)}).encode(),
            "limit_exceeded",
        )

    def test_unknown_operation_and_unknown_request_key_are_rejected(self) -> None:
        self.assert_blocked(
            json.dumps({"operation": "publish"}).encode(), "operation_invalid"
        )
        packet = base_packet()
        self.assert_blocked(
            json.dumps(
                {"operation": "validate", "artifact": packet, "extra": 1}
            ).encode(),
            "request_schema",
        )
        self.assert_blocked(json.dumps([1, 2]).encode(), "request_invalid")

    def test_completion_error_still_reports_incomplete(self) -> None:
        result = self.assert_blocked(
            json.dumps({"operation": "completion_check", "artifact": {}}).encode()
        )
        self.assertFalse(result["complete"])

    def test_script_has_no_network_or_write_capability_and_writes_nothing(self) -> None:
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"), filename=str(SCRIPT))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue(
            imported
            <= {"__future__", "hashlib", "json", "re", "sys", "typing", "unicodedata"},
            imported,
        )
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(
                    node.func.id, {"open", "eval", "exec", "compile", "__import__"}
                )
        with tempfile.TemporaryDirectory() as cwd:
            before = sorted(os.listdir(cwd))
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            subprocess.run(
                [sys.executable, "-I", "-B", str(SCRIPT)],
                input=json.dumps(validate_request(base_packet())).encode(),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
                env=env,
                check=True,
                timeout=60,
            )
            self.assertEqual(sorted(os.listdir(cwd)), before)

    def test_output_is_canonical_json_with_trailing_newline(self) -> None:
        returncode, out, err = run_raw(
            json.dumps(validate_request(base_packet())).encode()
        )
        self.assertEqual((returncode, err), (0, b""))
        self.assertTrue(out.endswith(b"\n"))
        self.assertEqual(out[:-1], canon(json.loads(out)))


if __name__ == "__main__":
    unittest.main()
