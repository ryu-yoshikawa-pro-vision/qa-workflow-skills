"""Validate the Project Context owner's concise decision summary."""

from __future__ import annotations

from typing import Any

from scripts.skills.evals.deterministic.markdown_parser import parse_bullets
from scripts.skills.evals.deterministic.result import EvalResult

STATES = {"current", "incomplete", "draft", "blocked"}
REQUIRED = (
    "依頼と対象範囲",
    "参照した正本・許可範囲",
    "依頼に必要なDEC/ASM・stable key",
    "不足情報・読取不能と影響",
    "変更差分と根拠",
    "保存先と通常ファイルの保存・検証結果",
    "未完了と再開条件",
)


def validate(text: str, expected: dict[str, Any], eval_id: str) -> EvalResult:
    result = EvalResult("project-context", eval_id)
    bullets = parse_bullets(text)
    state = bullets.get("判定状態")
    result.add(
        "PC-D001",
        text.startswith("# Project Contextの確認・変更") and state in STATES,
        "判断状態と正規出力見出しがあること",
    )
    for index, key in enumerate(REQUIRED, start=2):
        result.add(f"PC-D{index:03d}", bool(bullets.get(key)), f"{key}を明示すること")
    result.add(
        "PC-D009",
        state == expected.get("status") if "status" in expected else True,
        "fixtureと判断状態が一致すること",
    )
    storage = bullets.get("保存先と通常ファイルの保存・検証結果", "")
    result.add(
        "PC-D010",
        bool(storage)
        and not (state in {"draft", "blocked", "incomplete"} and storage == "保存済み"),
        "未保存のdraftを保存済みと表記しないこと",
    )
    return result
