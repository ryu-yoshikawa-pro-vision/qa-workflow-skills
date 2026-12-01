"""Project Context parsing and meaning-preserving content preparation."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

SHARED = Path(__file__).resolve().parents[2] / "qa-workflow"
sys.path.insert(0, str(SHARED / "scripts"))

from artifact_graph import (  # noqa: E402
    parse_project_context,
    validate_required_context_fields,
)
from project_context_ids import handle as identity_handle  # noqa: E402

MAX_BYTES = 16 * 1024 * 1024
TEMPLATE = SHARED / "assets" / "project-context-template.md"
HEADING = re.compile(r"^## (\d+)\.\s", re.MULTILINE)
PROJECT = re.compile(r"(?m)^- プロジェクト:[^\n]*$")
START = re.compile(
    r"<!-- qa-context-field:start key=([a-zA-Z0-9_.-]+) "
    r"type=(scalar|path|ordered_text|ordered_lines) -->"
)
END = "<!-- qa-context-field:end -->"


class Invalid(ValueError):
    pass


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise Invalid("duplicate_json_key")
        result[key] = value
    return result


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise Invalid(f"{name}_invalid")
    return value


def _single_line(value: Any, name: str) -> str:
    value = _text(value, name)
    if "\n" in value or "\r" in value:
        raise Invalid(f"{name}_multiline")
    return value


def _structure(markdown: str) -> None:
    sections = [int(match.group(1)) for match in HEADING.finditer(markdown)]
    if sections != list(range(1, 17)):
        raise Invalid("project_context_16_sections_required")
    if len(PROJECT.findall(markdown)) != 1:
        raise Invalid("project_identity_ambiguous")
    parsed = parse_project_context(markdown)
    if not parsed["complete"]:
        raise Invalid("stable_key_parse_unresolved")


def _project_name(markdown: str) -> str:
    row = PROJECT.findall(markdown)
    if len(row) != 1:
        raise Invalid("project_identity_ambiguous")
    return row[0].split(":", 1)[1].strip()


def _identity_compat(markdown: str) -> str:
    """Adapt legacy two-dash table separators for existing ID validation.

    Validation reads a normalized copy; existing document bytes stay unchanged.
    """
    return re.sub(r"(?m)^(\|\s*)--(\s*\|)", r"\1---\2", markdown)


def _inspection(markdown: str, required_keys: list[str]) -> dict[str, Any]:
    _structure(markdown)
    if not _project_name(markdown):
        raise Invalid("project_identity_missing")
    if not isinstance(required_keys, list) or any(
        not isinstance(v, str) or not v for v in required_keys
    ):
        raise Invalid("required_keys_invalid")
    if len(required_keys) != len(set(required_keys)):
        raise Invalid("required_keys_duplicated")
    parsed = parse_project_context(markdown)
    validation = validate_required_context_fields(parsed, required_keys)
    decisions = identity_handle(
        {
            "operation": "validate-history",
            "previous_artifact_markdown": None,
            "artifact_markdown": _identity_compat(markdown),
        }
    )
    if not decisions["valid"]:
        raise Invalid("dec_asm_structure_invalid")
    return {
        "required": validation,
        "fields": parsed["fields"],
        "decision_ids": decisions["payload"]["decision_ids"],
        "assumption_ids": decisions["payload"]["assumption_ids"],
    }


def inspect(request: dict[str, Any]) -> dict[str, Any]:
    markdown = _text(request.get("markdown"), "markdown")
    required = request.get("required_keys")
    view = _inspection(markdown, required)
    return {
        "status": "current"
        if view["required"]["status"] == "resolved"
        else "incomplete",
        "project_name": _project_name(markdown),
        "required": view["required"],
        "fields": view["fields"],
        "decision_ids": view["decision_ids"],
        "assumption_ids": view["assumption_ids"],
    }


def _apply_sections(markdown: str, updates: Any) -> str:
    """Replace only named human-readable sections, preserving DEC/ASM and graph."""
    if not isinstance(updates, dict) or not updates:
        raise Invalid("section_updates_required")
    numbers: dict[int, str] = {}
    for raw_number, body in updates.items():
        if not isinstance(raw_number, str) or not raw_number.isdigit():
            raise Invalid("section_key_invalid")
        number = int(raw_number)
        if number not in {*range(1, 12), 15} or number in numbers:
            raise Invalid("section_not_editable")
        if not isinstance(body, str) or not body.strip():
            raise Invalid("section_content_invalid")
        if (
            "<!--" in body
            or "-->" in body
            or "\x00" in body
            or re.search(r"(?m)^## \d+\.\s", body)
        ):
            raise Invalid("section_content_unsafe")
        numbers[number] = body.strip("\n")
    original_project = _project_name(markdown)
    lines = markdown.splitlines(keepends=True)
    for number in sorted(numbers, reverse=True):
        heading = re.compile(rf"^## {number}\.\s")
        start = next((i for i, line in enumerate(lines) if heading.match(line)), None)
        if start is None:
            raise Invalid("section_missing")
        following = next(
            (i for i in range(start + 1, len(lines)) if HEADING.match(lines[i])),
            len(lines),
        )
        body_lines = [value + "\n" for value in numbers[number].split("\n")]
        lines[start + 1 : following] = ["\n", *body_lines, "\n"]
    edited = "".join(lines)
    _inspection(edited, [])
    if _project_name(edited) != original_project:
        raise Invalid("project_identity_changed")
    return edited


def prepare_sections(request: dict[str, Any]) -> dict[str, Any]:
    """Edit selected narrative sections while preserving DEC/ASM and stable fields."""
    markdown = _text(request.get("markdown"), "markdown")
    _inspection(markdown, [])
    candidate = _apply_sections(markdown, request.get("section_updates"))
    history = identity_handle(
        {
            "operation": "validate-history",
            "previous_artifact_markdown": _identity_compat(markdown),
            "artifact_markdown": _identity_compat(candidate),
        }
    )
    if not history["valid"]:
        raise Invalid("dec_asm_history_invalid")
    return {
        "status": "draft",
        "artifact_markdown": candidate,
        "changed_sections": sorted(request["section_updates"], key=int),
    }


def prepare_create(request: dict[str, Any]) -> dict[str, Any]:
    """Materialize the existing Project Context template from supplied facts."""
    project = _single_line(request.get("project_name"), "project_name")
    template = TEMPLATE.read_text(encoding="utf-8")
    if len(PROJECT.findall(template)) != 1:
        raise Invalid("shared_template_identity_invalid")
    markdown = _identity_compat(
        PROJECT.sub(lambda _: "- プロジェクト: " + project, template)
    )
    _inspection(markdown, [])
    if request.get("section_updates") is not None:
        markdown = _apply_sections(markdown, request["section_updates"])
    return {
        "status": "draft",
        "artifact_markdown": markdown,
    }


def prepare_update(request: dict[str, Any]) -> dict[str, Any]:
    """Update registered stable fields and preserve the DEC/ASM identity history."""
    markdown = _text(request.get("markdown"), "markdown")
    _inspection(markdown, [])
    updates = request.get("updates")
    if not isinstance(updates, dict) or not updates:
        raise Invalid("updates_required")
    modified = markdown
    parsed = parse_project_context(markdown)["fields"]
    for key, value in updates.items():
        if key not in parsed:
            raise Invalid(f"unknown_stable_field:{key}")
        if not isinstance(value, str) or "<!--" in value or "-->" in value:
            raise Invalid(f"unsafe_field_value:{key}")
        if any(ord(char) < 32 and char not in "\r\n\t" for char in value):
            raise Invalid(f"control_character_in_field:{key}")
        kind = parsed[key]["type"]
        if kind in {"scalar", "path"} and ("\n" in value or "\r" in value):
            raise Invalid(f"single_line_field_required:{key}")
        if kind == "path" and value.strip() not in {"", "UNKNOWN", "N/A", "（未設定）"}:
            if (
                PurePosixPath(value).is_absolute()
                or PureWindowsPath(value).drive
                or PureWindowsPath(value).is_absolute()
                or value.startswith("~")
                or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", value)
                or ".." in re.split(r"[/\\\\]", value)
            ):
                raise Invalid(f"project_local_path_required:{key}")
        start = f"<!-- qa-context-field:start key={key} type={kind} -->"
        if modified.count(start) != 1:
            raise Invalid(f"ambiguous_field:{key}")
        open_at = modified.index(start) + len(start)
        close_at = modified.find(END, open_at)
        if close_at < 0:
            raise Invalid(f"missing_field_end:{key}")
        if START.search(modified, open_at, close_at):
            raise Invalid(f"nested_field:{key}")
        modified = modified[:open_at] + "\n\n" + value + "\n\n" + modified[close_at:]
    _inspection(modified, [])
    historic = identity_handle(
        {
            "operation": "validate-history",
            "previous_artifact_markdown": _identity_compat(markdown),
            "artifact_markdown": _identity_compat(modified),
        }
    )
    if not historic["valid"]:
        raise Invalid("dec_asm_history_invalid")
    return {
        "status": "draft",
        "artifact_markdown": modified,
        "changed_keys": sorted(updates),
    }


def _id_table_lines(markdown: str, section: int) -> tuple[list[str], int, int]:
    """Locate the single DEC/ASM ID table without discarding surrounding prose."""
    lines = markdown.splitlines(keepends=True)
    heading = re.compile(rf"^## {section}\.\s")
    next_heading = re.compile(rf"^## {section + 1}\.\s")
    starts = [i for i, line in enumerate(lines) if heading.match(line)]
    if len(starts) != 1:
        raise Invalid("id_table_section_ambiguous")
    start = starts[0]
    end = next(
        (i for i in range(start + 1, len(lines)) if next_heading.match(lines[i])),
        len(lines),
    )
    indices = [
        i for i in range(start + 1, end) if lines[i].lstrip().startswith("| ID |")
    ]
    if len(indices) != 1:
        raise Invalid("id_table_ambiguous")
    first = indices[0]
    last = first
    while last < end and lines[last].lstrip().startswith("|"):
        last += 1
    if last <= first + 1:
        raise Invalid("id_table_missing_separator")
    return lines, first, last


def _overlay_id_tables(original: str, materialized: str) -> str:
    """Retain existing narratives and other sections, replacing only ID rows."""
    merged = original
    for section in (13, 12):
        base_lines, first, last = _id_table_lines(merged, section)
        new_lines, new_first, new_last = _id_table_lines(materialized, section)
        merged = "".join(
            base_lines[:first] + new_lines[new_first:new_last] + base_lines[last:]
        )
    return merged


def prepare_ids(request: dict[str, Any]) -> dict[str, Any]:
    """Delegate stable DEC/ASM allocation and preserve all unrelated sections."""
    markdown = _text(request.get("markdown"), "markdown")
    _inspection(markdown, [])
    mode = request.get("artifact_mode")
    if mode not in {"create", "update"}:
        raise Invalid("artifact_mode_invalid")
    decisions = request.get("decisions")
    assumptions = request.get("assumptions")
    result = identity_handle(
        {
            "operation": "materialize",
            "artifact_mode": mode,
            "previous_artifact_markdown": (
                _identity_compat(markdown) if mode == "update" else None
            ),
            "artifact_markdown": _identity_compat(markdown),
            "decisions": decisions,
            "assumptions": assumptions,
        }
    )
    if not result["valid"]:
        raise Invalid("dec_asm_materialize_invalid")
    merged = _overlay_id_tables(markdown, result["payload"]["artifact_markdown"])
    _inspection(merged, [])
    check = identity_handle(
        {
            "operation": "validate-history",
            "previous_artifact_markdown": (
                _identity_compat(markdown) if mode == "update" else None
            ),
            "artifact_markdown": _identity_compat(merged),
        }
    )
    if not check["valid"]:
        raise Invalid("dec_asm_history_invalid")
    return {
        "status": "draft",
        "artifact_mode": mode,
        "artifact_markdown": merged,
        "allocated_ids": result["payload"]["allocated_ids"],
        "decision_ids": check["payload"]["decision_ids"],
        "assumption_ids": check["payload"]["assumption_ids"],
    }


def handle(request: Any) -> dict[str, Any]:
    try:
        if not isinstance(request, dict):
            raise Invalid("request_invalid")
        op = request.get("operation")
        if op == "inspect":
            return inspect(request)
        if op == "prepare-create":
            return prepare_create(request)
        if op == "prepare-update":
            return prepare_update(request)
        if op == "prepare-ids":
            return prepare_ids(request)
        if op == "prepare-sections":
            return prepare_sections(request)
        raise Invalid("operation_invalid")
    except (Invalid, KeyError, ValueError, TypeError, RecursionError) as exc:
        return {"status": "blocked", "reason": str(exc)}


def main() -> int:
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise Invalid("input_too_large")
        result = handle(json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs))
    except (Invalid, UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        result = {"status": "blocked", "reason": str(exc)}
    sys.stdout.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
