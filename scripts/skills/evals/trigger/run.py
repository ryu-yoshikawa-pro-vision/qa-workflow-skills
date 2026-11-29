"""Real-agent trigger evaluation runner (Claude Code or Codex CLI).

Every Skill of the repository is made available at the same time in an isolated
workspace. Claude Code uses ``.claude/skills/<name>`` and its Skill/read events;
Codex uses ``.agents/skills/<name>`` and successful exact ``SKILL.md`` reads in
its JSONL events. Triggering is never inferred from answer text.

Run rules (EVALS.md): ``trigger_rate = triggers / valid attempts``; a positive
query passes at ``> 0.5``, a negative query at ``< 0.5``. A timed-out, killed or
otherwise unobserved attempt is *invalid*: it is kept in the log and excluded
from the rate, never counted as "not triggered".

Examples::

    python scripts/skills/evals/trigger/run.py --skills defect-management \\
        --queries-per-class 2 --repeat 3 --estimate
    python scripts/skills/evals/trigger/run.py --skills defect-management \\
        --queries-per-class 2 --repeat 3 --out results.jsonl
    python scripts/skills/evals/trigger/run.py --client codex --skills \\
        defect-management --queries-per-class 2 --repeat 3 --out results.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
SKILLS_ROOT = REPO_ROOT / "skills"
DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_CODEX_MODEL = "gpt-6-luna"
DEFAULT_TIMEOUT_SECONDS = 180
DEFAULT_MAX_TURNS = 6
OBSERVED_SECONDS_PER_RUN = 15  # measured: mean 14.8 s per run (2026-11-13, early stop)
PARENT_SESSION_ENV = (
    "CLAUDECODE",
    "CLAUDE_CODE_CHILD_SESSION",
    "CLAUDE_CODE_SESSION_ID",
    "CLAUDE_PID",
    "CLAUDE_EFFORT",
    "CLAUDE_CODE_MESSAGING_SOCKET",
    "CLAUDE_CODE_SESSION_ATTENDED",
    "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_CODE_EXECPATH",
    "CLAUDE_CODE_MESSAGING_TOKEN",
)
CODEX_PARENT_SESSION_ENV = ("CODEX_SESSION_ID", "CODEX_THREAD_ID", "CODEX_TOOL_CALL_ID")


def repository_skills(skills_root: Path = SKILLS_ROOT) -> list[str]:
    return sorted(p.parent.name for p in skills_root.glob("*/SKILL.md"))


def select_queries(
    skills: list[str],
    per_class: int,
    *,
    skills_root: Path = SKILLS_ROOT,
    dataset: str = "validation_queries.json",
) -> list[dict[str, Any]]:
    """First ``per_class`` positive and negative queries of each Skill, in file order."""
    selected = []
    for skill in skills:
        rows = json.loads(
            (skills_root / skill / "evals" / "trigger" / dataset).read_text(
                encoding="utf-8"
            )
        )
        for flag in (True, False):
            picked = [r for r in rows if r["should_trigger"] is flag][:per_class]
            for index, row in enumerate(picked):
                selected.append(
                    {
                        "skill": skill,
                        "should_trigger": flag,
                        "query": row["query"],
                        "query_id": f"{skill}:{dataset.split('_')[0]}:{'pos' if flag else 'neg'}:{index}",
                    }
                )
    return selected


def build_workspace(
    workdir: Path, skills_root: Path = SKILLS_ROOT, *, client: str = "claude"
) -> list[str]:
    """Make every repository Skill available without evaluation data."""
    if client not in {"claude", "codex"}:
        raise ValueError(f"unsupported client: {client}")
    target = workdir / (".claude" if client == "claude" else ".agents") / "skills"
    if target.exists():
        shutil.rmtree(target)
    names = repository_skills(skills_root)
    for name in names:
        shutil.copytree(
            skills_root / name,
            target / name,
            ignore=shutil.ignore_patterns("evals", "tests", "__pycache__"),
        )
    return names


def make_attempt_workspace(template: Path, attempt_root: Path) -> Path:
    """Copy the shared read-only template into one disposable attempt workspace."""
    workdir = attempt_root / "workspace"
    shutil.copytree(template, workdir)
    return workdir


def clean_environment(config_dir: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in PARENT_SESSION_ENV}
    env["CLAUDE_CONFIG_DIR"] = str(config_dir)
    return env


def clean_codex_environment() -> dict[str, str]:
    """Remove inherited Codex session identity while retaining safety settings."""
    env = dict(os.environ)
    for name in CODEX_PARENT_SESSION_ENV:
        env.pop(name, None)
    return env


def make_config_dir(base: Path, credentials: Path) -> Path:
    """Isolated config: credentials only, so no memory, settings or user skills load.

    The credentials file is linked (not copied) so a refreshed token is written
    back to the original instead of rotating it away.
    """
    config = base / "config"
    config.mkdir(parents=True, exist_ok=True)
    link = config / ".credentials.json"
    if not link.exists():
        link.symlink_to(credentials)
    return config


SKILL_MD_MARKER = "/.claude/skills/"


def _tool_uses(line: str) -> list[dict[str, Any]]:
    try:
        event = json.loads(line)
    except ValueError:
        return []
    if not isinstance(event, dict) or event.get("type") != "assistant":
        return []
    content = (event.get("message") or {}).get("content")
    if not isinstance(content, list):
        return []
    return [b for b in content if isinstance(b, dict) and b.get("type") == "tool_use"]


def skill_loads_in_line(line: str) -> list[tuple[str, str]]:
    """``(skill, method)`` for each Skill load in one stream-json line.

    ``method`` is ``skill_tool`` (the ``Skill`` tool) or ``read_skill_md`` (the
    model read ``.claude/skills/<name>/SKILL.md`` directly, which loads the same
    instructions). Reading any other file of a Skill, or mentioning a Skill in
    text, is not a load.
    """
    loads: list[tuple[str, str]] = []
    for block in _tool_uses(line):
        tool_input = block.get("input")
        if not isinstance(tool_input, dict):
            continue
        if block.get("name") == "Skill" and isinstance(tool_input.get("skill"), str):
            loads.append((tool_input["skill"], "skill_tool"))
        elif block.get("name") == "Read" and isinstance(
            tool_input.get("file_path"), str
        ):
            path = tool_input["file_path"].replace("\\", "/")
            head, marker, tail = path.rpartition(SKILL_MD_MARKER)
            parts = tail.split("/")
            if marker and len(parts) == 2 and parts[1] == "SKILL.md" and parts[0]:
                loads.append((parts[0], "read_skill_md"))
    return loads


def skill_loads(stream: str) -> list[tuple[str, str]]:
    return [load for line in stream.splitlines() for load in skill_loads_in_line(line)]


def invoked_skills(stream: str) -> list[str]:
    """Skills loaded (by either method) in a stream-json log, in order."""
    return [name for name, _ in skill_loads(stream)]


def skill_call_in_line(line: str) -> str | None:
    """The first Skill loaded in one stream-json line, if any."""
    loads = skill_loads_in_line(line)
    return loads[0][0] if loads else None


CODEX_SKILL_READ = re.compile(
    r"(?:^|[^A-Za-z0-9_-])\.agents/skills/([a-z0-9-]+)/SKILL\.md(?:\b|[\"'])"
)
CODEX_READ_COMMAND = re.compile(r"\b(?:cat|sed|head|tail|less|more|awk)\b")
CODEX_SKILL_FRONTMATTER = re.compile(r"(?:^|\n)---\s*\nname:\s*([a-z0-9-]+)\s*\n")


def codex_skill_loads_in_event(event: dict[str, Any]) -> list[tuple[str, str]]:
    """Return successful reads of an exact Skill instruction file from a Codex event."""
    if event.get("type") != "item.completed":
        return []
    item = event.get("item")
    if not isinstance(item, dict) or item.get("type") != "command_execution":
        return []
    command = item.get("command")
    if not isinstance(command, str) or not CODEX_READ_COMMAND.search(command):
        return []
    matches = [match.group(1) for match in CODEX_SKILL_READ.finditer(command)]
    if item.get("exit_code") == 0:
        return [(name, "read_skill_md") for name in matches]

    # A compound shell command can read SKILL.md successfully and then exit
    # nonzero because a later rg/git command found no files or no repository.
    # Count only when the event output contains that exact Skill's frontmatter;
    # a failed cat of a missing path therefore remains a non-load.
    output = item.get("aggregated_output")
    if not isinstance(output, str):
        return []
    output_names = {
        match.group(1) for match in CODEX_SKILL_FRONTMATTER.finditer(output)
    }
    return [(name, "read_skill_md") for name in matches if name in output_names]


def codex_skill_loads(stream: str) -> list[tuple[str, str]]:
    loads: list[tuple[str, str]] = []
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            loads.extend(codex_skill_loads_in_event(event))
    return loads


def classify_codex_attempt(
    stream: str,
    *,
    timed_out: bool,
    returncode: int | None,
    early_skill: bool = False,
    outside_workspace: bool = False,
) -> str:
    """A Skill read is observed evidence; no-trigger needs a completed Codex turn."""
    if timed_out:
        return "invalid_timeout"
    events = []
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    if outside_workspace:
        return "invalid_out_of_workspace"
    if not any(event.get("type") == "thread.started" for event in events):
        return "invalid_no_result"
    if any(_uses_external_tool(event) for event in events):
        return "invalid_external_tool"
    if early_skill:
        return "valid"
    if any(
        event.get("type") in {"turn.failed", "error"} or event.get("status") == "failed"
        for event in events
    ):
        return "invalid_error"
    if returncode != 0 or not any(
        event.get("type") == "turn.completed" for event in events
    ):
        return "invalid_no_result"
    return "valid"


def _uses_external_tool(event: dict[str, Any]) -> bool:
    """Reject web search and non-Codex MCP access in repository-only runs."""
    item = event.get("item")
    if not isinstance(item, dict):
        return False
    if item.get("type") == "web_search":
        return True
    return item.get("type") == "mcp_tool_call" and item.get("server") != "codex"


_ABSOLUTE_PATH_IN_COMMAND = re.compile(r"(?<![A-Za-z0-9_.:/+-])/(?:[^\s\"'<>|;&]+)")
_RELATIVE_PARENT_PATH = re.compile(r"(?:^|[=:/])(?:\.\./)+")
_OUTSIDE_PATH_VARIABLE = re.compile(
    r"(?:\$\{?(?:HOME|CODEX_HOME|TMPDIR)\}?|~(?:[A-Za-z0-9_.-]+)?(?:/|$))"
)
_SYSTEM_COMMAND_DIRS = ("/bin/", "/usr/bin/", "/usr/local/bin/")


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(root.resolve(strict=False))
    except ValueError:
        return False
    return True


def _codex_shell_script(command: str) -> str:
    """Extract the shell payload from the command string in a Codex event."""
    try:
        argv = shlex.split(command)
    except ValueError:
        return command
    for index, value in enumerate(argv[:-1]):
        if value in {"-c", "-lc", "-ec", "-lec"}:
            return argv[index + 1]
    return command


def codex_command_uses_outside_workspace(event: dict[str, Any], workdir: Path) -> bool:
    """Detect command executions that reference paths outside their query workspace.

    Codex reports a ``command_execution`` in ``item.started`` before returning its
    output. Rejecting it there prevents an out-of-scope read from becoming a valid
    trigger observation. System executable paths and ``/dev/null`` are allowed;
    file operands must resolve inside the per-attempt workspace.
    """
    item = event.get("item")
    if not isinstance(item, dict) or item.get("type") != "command_execution":
        return False

    cwd = item.get("cwd")
    if isinstance(cwd, str):
        cwd_path = Path(cwd)
        if not cwd_path.is_absolute():
            cwd_path = workdir / cwd_path
        if not _is_within(cwd_path, workdir):
            return True

    command = item.get("command")
    if not isinstance(command, str):
        return False
    script = _codex_shell_script(command)
    if _OUTSIDE_PATH_VARIABLE.search(script):
        return True

    try:
        lexer = shlex.shlex(script, posix=True, punctuation_chars=";&|<>()")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        # A malformed command cannot be safely scoped. Fail closed.
        return True

    command_position = True
    skip_glob = False
    for token in tokens:
        if token in {";", "&&", "||", "|", "&", "(", ")"}:
            command_position = token in {";", "&&", "||", "|", "&", "("}
            continue
        if skip_glob:
            skip_glob = False
            command_position = False
            continue
        if token in {"-g", "--glob", "--iglob"}:
            skip_glob = True
            command_position = False
            continue
        if token.startswith(("--glob=", "--iglob=")):
            command_position = False
            continue
        if token == ".." or _RELATIVE_PARENT_PATH.search(token):
            return True
        if command_position and "=" in token and not token.startswith("/"):
            # Shell assignment before a command, such as FOO=1 rg ...
            continue
        for match in _ABSOLUTE_PATH_IN_COMMAND.finditer(token):
            value = match.group(0).rstrip(",:.)]")
            if value == "/dev/null":
                continue
            if _is_within(Path(value), workdir):
                continue
            if command_position and value.startswith(_SYSTEM_COMMAND_DIRS):
                continue
            return True
        command_position = False
    return False


def run_codex_attempt(
    entry: dict[str, Any],
    attempt: int,
    *,
    workdir: Path,
    model: str,
    timeout: int,
    log_dir: Path,
) -> dict[str, Any]:
    """Run one isolated Codex query and stop at the first observed Skill read."""
    command = [
        "codex",
        "--no-daemon",
        "--strict-config",
        # App integrations inherit access to user-connected GitHub/Drive/etc.
        # The evaluation contract permits repository-local inputs only.
        "--disable",
        "apps",
        "exec",
        "--json",
        "--sandbox",
        # Use the established Codex CLI sandbox for write isolation.
        "workspace-write",
        "--ephemeral",
        "--ignore-user-config",
        "-c",
        "mcp_servers={}",
        "-c",
        'web_search="disabled"',
        "--skip-git-repo-check",
        "--model",
        model,
        "-c",
        'model_reasoning_effort="max"',
        "-C",
        str(workdir),
        "-",
    ]
    started = time.monotonic()
    log_dir.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", entry["query_id"])
    log_path = log_dir / f"{safe_id}-attempt-{attempt}.jsonl"
    stderr_path = log_dir / f"{safe_id}-attempt-{attempt}.stderr.txt"
    stderr_file = stderr_path.open("w", encoding="utf-8")
    try:
        process = subprocess.Popen(
            command,
            cwd=workdir,
            env=clean_codex_environment(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr_file,
            text=True,
            encoding="utf-8",
            errors="replace",
            start_new_session=True,
            bufsize=1,
        )
    except OSError as exc:
        stderr_file.write(f"{exc}\n")
        stderr_file.close()
        log_path.write_text("", encoding="utf-8")
        empty_log_hash = hashlib.sha256(b"").hexdigest()
        return {
            "query_id": entry["query_id"],
            "skill": entry["skill"],
            "should_trigger": entry["should_trigger"],
            "attempt": attempt,
            "status": "invalid_no_result",
            "invoked_skills": [],
            "load_methods": [],
            "target_triggered": False,
            "stopped_at_first_skill_call": False,
            "seconds": round(time.monotonic() - started, 1),
            "event_log_ref": str(log_path),
            "event_log_sha256": empty_log_hash,
            "stderr_ref": str(stderr_path),
            "stream_tail": "",
        }
    assert process.stdin is not None and process.stdout is not None
    try:
        process.stdin.write(entry["query"])
        process.stdin.close()
    except BrokenPipeError:
        pass
    timed_out = threading.Event()

    def kill() -> None:
        try:
            process.kill()
        except OSError:
            pass
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            pass

    def reap() -> None:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            kill()
            process.wait(timeout=10)

    def on_timeout() -> None:
        timed_out.set()
        kill()

    timer = threading.Timer(timeout, on_timeout)
    timer.start()
    lines: list[str] = []
    early_loads: list[tuple[str, str]] = []
    outside_workspace = False
    try:
        for line in process.stdout:
            lines.append(line)
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                if codex_command_uses_outside_workspace(event, workdir):
                    outside_workspace = True
                    kill()
                    break
                early_loads = codex_skill_loads_in_event(event)
            if early_loads:
                kill()
                break
    finally:
        timer.cancel()
        if process.poll() is None:
            kill()
        reap()
        stderr_file.close()
    stream = "".join(lines)
    log_path.write_text(stream, encoding="utf-8")
    status = classify_codex_attempt(
        stream,
        timed_out=timed_out.is_set(),
        returncode=process.returncode,
        early_skill=bool(early_loads),
        outside_workspace=outside_workspace,
    )
    loaded = (
        [name for name, _ in codex_skill_loads(stream)] if status == "valid" else []
    )
    return {
        "query_id": entry["query_id"],
        "skill": entry["skill"],
        "should_trigger": entry["should_trigger"],
        "attempt": attempt,
        "status": status,
        "invoked_skills": loaded,
        "load_methods": [method for _, method in early_loads]
        if status == "valid"
        else [],
        "target_triggered": entry["skill"] in loaded,
        "stopped_at_first_skill_call": bool(early_loads),
        "seconds": round(time.monotonic() - started, 1),
        "event_log_ref": str(log_path),
        "event_log_sha256": hashlib.sha256(stream.encode("utf-8")).hexdigest(),
        "stderr_ref": str(stderr_path),
        "stream_tail": stream[-300:] if status != "valid" else "",
    }


def observed_result(stream: str) -> dict[str, Any] | None:
    for line in reversed(stream.splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "result":
            return event
    return None


def classify_attempt(stream: str, *, timed_out: bool, returncode: int | None) -> str:
    """``valid`` only when a result event was observed for a finished process."""
    if timed_out:
        return "invalid_timeout"
    result = observed_result(stream)
    init_seen = '"subtype":"init"' in stream.replace(" ", "")
    if result is None or not init_seen:
        return "invalid_no_result"
    if result.get("is_error") and result.get("subtype") not in {
        "error_max_turns",
        "success",
    }:
        return "invalid_error"
    return "valid"


def run_attempt(
    entry: dict[str, Any],
    attempt: int,
    *,
    workdir: Path,
    config_dir: Path,
    model: str,
    timeout: int,
    max_turns: int = DEFAULT_MAX_TURNS,
) -> dict[str, Any]:
    """Run one query. The decision is observed at the first ``Skill`` tool call.

    The process is stopped as soon as a Skill is loaded (the decision is made).
    Without a Skill call it runs until the turn limit, so a model that first
    explores the workspace is not cut off before it chooses. A run that does not
    finish within ``timeout`` is invalid and never counted as "not triggered".
    """
    command = [
        "claude",
        "-p",
        entry["query"],
        "--model",
        model,
        "--output-format",
        "stream-json",
        "--verbose",
        "--no-session-persistence",
        "--permission-mode",
        "dontAsk",
        "--allowedTools",
        "Skill",
        "--max-turns",
        str(max_turns),
    ]
    started = time.monotonic()
    process = subprocess.Popen(
        command,
        cwd=workdir,
        env=clean_environment(config_dir),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,
    )
    timed_out = threading.Event()

    def kill() -> None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def on_timeout() -> None:
        timed_out.set()
        kill()

    timer = threading.Timer(timeout, on_timeout)
    timer.start()
    lines: list[str] = []
    early_skill: str | None = None
    try:
        assert process.stdout is not None
        for line in process.stdout:
            lines.append(line)
            early_skill = skill_call_in_line(line)
            if early_skill is not None:
                kill()
                break
    finally:
        timer.cancel()
        process.wait()
    stream = "".join(lines)
    if timed_out.is_set():
        status = "invalid_timeout"
    elif early_skill is not None:
        status = (
            "valid"
            if '"subtype":"init"' in stream.replace(" ", "")
            else ("invalid_no_result")
        )
    else:
        status = classify_attempt(
            stream, timed_out=False, returncode=process.returncode
        )
    loaded = invoked_skills(stream) if status == "valid" else []
    return {
        "query_id": entry["query_id"],
        "skill": entry["skill"],
        "should_trigger": entry["should_trigger"],
        "attempt": attempt,
        "status": status,
        "invoked_skills": loaded,
        "load_methods": [m for _, m in skill_loads(stream)][:1]
        if status == "valid"
        else [],
        "target_triggered": entry["skill"] in loaded,
        "stopped_at_first_skill_call": early_skill is not None,
        "seconds": round(time.monotonic() - started, 1),
        "stream_tail": stream[-300:] if status != "valid" else "",
    }


def aggregate(
    attempts: list[dict[str, Any]], *, minimum_valid: int = 2
) -> list[dict[str, Any]]:
    """Per-query rates over valid attempts, with the repository thresholds."""
    by_query: dict[str, list[dict[str, Any]]] = {}
    for row in attempts:
        by_query.setdefault(row["query_id"], []).append(row)
    summary = []
    for query_id, rows in sorted(by_query.items()):
        valid = [r for r in rows if r["status"] == "valid"]
        should = rows[0]["should_trigger"]
        triggers = sum(r["target_triggered"] for r in valid)
        rate = triggers / len(valid) if valid else None
        if len(valid) < minimum_valid or rate is None:
            verdict = "insufficient_valid_attempts"
        elif should:
            verdict = "pass" if rate > 0.5 else "fail"
        else:
            verdict = "pass" if rate < 0.5 else "fail"
        summary.append(
            {
                "query_id": query_id,
                "skill": rows[0]["skill"],
                "should_trigger": should,
                "attempts": len(rows),
                "valid_attempts": len(valid),
                "invalid_attempts": len(rows) - len(valid),
                "trigger_rate": rate,
                "other_skills_loaded": sorted(
                    {
                        s
                        for r in valid
                        for s in r["invoked_skills"]
                        if s != rows[0]["skill"]
                    }
                ),
                "verdict": verdict,
            }
        )
    return summary


def run_codex_jobs(
    jobs: list[tuple[dict[str, Any], int]],
    runner: Any,
    *,
    concurrency: int,
) -> tuple[list[dict[str, Any]], str, str | None]:
    """Preflight positive and negative cases, then stop on invalid scope/runtime."""
    representatives: list[tuple[dict[str, Any], int]] = []
    for should_trigger in (True, False):
        representative = next(
            (job for job in jobs if job[0]["should_trigger"] is should_trigger),
            None,
        )
        if representative is not None and representative not in representatives:
            representatives.append(representative)

    attempts: list[dict[str, Any]] = []
    previous_invalid_status: str | None = None
    repeated_invalid_status: str | None = None
    for job in representatives:
        row = runner(job)
        attempts.append(row)
        if row["status"] != "valid":
            return attempts, "aborted_preflight", row["status"]

    remaining = [job for job in jobs if job not in representatives]
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        for start in range(0, len(remaining), concurrency):
            batch = remaining[start : start + concurrency]
            rows = list(pool.map(runner, batch))
            attempts.extend(rows)
            for row in rows:
                status = row["status"]
                if status == "valid":
                    previous_invalid_status = None
                    continue
                if status in {
                    "invalid_external_tool",
                    "invalid_no_result",
                    "invalid_out_of_workspace",
                }:
                    return attempts, "aborted_environment_or_scope", status
                if status == previous_invalid_status:
                    repeated_invalid_status = status
                    break
                previous_invalid_status = status
            if repeated_invalid_status is not None:
                return attempts, "aborted_repeated_invalid", repeated_invalid_status
    return attempts, "complete", None


def estimate(
    entries: list[dict[str, Any]], repeat: int, concurrency: int
) -> dict[str, Any]:
    runs = len(entries) * repeat
    return {
        "queries": len(entries),
        "runs": runs,
        "concurrency": concurrency,
        "assumed_seconds_per_run": OBSERVED_SECONDS_PER_RUN,
        "estimated_minutes": round(
            runs * OBSERVED_SECONDS_PER_RUN / concurrency / 60, 1
        ),
    }


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument(
        "--skills", nargs="+", required=True, help="Skills whose queries run"
    )
    cli.add_argument(
        "--skills-root",
        type=Path,
        default=SKILLS_ROOT,
        help="directory containing Skill snapshots (defaults to this repository)",
    )
    cli.add_argument("--client", choices=("claude", "codex"), default="claude")
    cli.add_argument("--queries-per-class", type=int, default=2)
    cli.add_argument("--dataset", default="validation_queries.json")
    cli.add_argument("--repeat", type=int, default=3)
    cli.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    cli.add_argument("--model")
    cli.add_argument("--max-turns", type=int, default=DEFAULT_MAX_TURNS)
    cli.add_argument(
        "--product-archive",
        type=Path,
        help="tar archive of the product source placed in the workspace",
    )
    cli.add_argument("--concurrency", type=int, default=3)
    cli.add_argument(
        "--credentials",
        type=Path,
        default=Path.home() / ".claude" / ".credentials.json",
    )
    cli.add_argument("--out", type=Path)
    cli.add_argument(
        "--log-dir",
        type=Path,
        help="Codex JSONL evidence directory (defaults beside --out)",
    )
    cli.add_argument(
        "--estimate", action="store_true", help="print the run count and exit"
    )
    args = cli.parse_args()
    args.model = args.model or (
        DEFAULT_MODEL if args.client == "claude" else DEFAULT_CODEX_MODEL
    )

    unknown = sorted(set(args.skills) - set(repository_skills(args.skills_root)))
    if unknown:
        print(f"unknown skills: {unknown}", file=sys.stderr)
        return 2
    entries = select_queries(
        args.skills,
        args.queries_per_class,
        skills_root=args.skills_root,
        dataset=args.dataset,
    )
    plan = estimate(entries, args.repeat, args.concurrency)
    if args.client == "codex":
        plan["assumed_seconds_per_run"] = None
        plan["estimated_minutes"] = None
    print(json.dumps(plan, ensure_ascii=False))
    if args.estimate:
        return 0
    if args.out is None:
        print("--out is required to run", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        workdir = base / "workspace"
        workdir.mkdir()
        loaded = build_workspace(workdir, args.skills_root, client=args.client)
        if args.product_archive is not None:
            product = workdir / "product"
            product.mkdir()
            subprocess.run(
                ["tar", "-xf", str(args.product_archive), "-C", str(product)],
                check=True,
            )
        jobs = [(entry, n) for entry in entries for n in range(1, args.repeat + 1)]
        if args.client == "claude":
            config = make_config_dir(base, args.credentials)

            def runner(job: tuple[dict[str, Any], int]) -> dict[str, Any]:
                return run_attempt(
                    job[0],
                    job[1],
                    workdir=workdir,
                    config_dir=config,
                    model=args.model,
                    timeout=args.timeout,
                    max_turns=args.max_turns,
                )
        else:
            log_dir = args.log_dir or args.out.with_name(f"{args.out.stem}-codex-logs")

            def runner(job: tuple[dict[str, Any], int]) -> dict[str, Any]:
                with tempfile.TemporaryDirectory(
                    prefix="qa-trigger-codex-attempt-"
                ) as attempt_temp:
                    attempt_workdir = make_attempt_workspace(
                        workdir, Path(attempt_temp)
                    )
                    return run_codex_attempt(
                        job[0],
                        job[1],
                        workdir=attempt_workdir,
                        model=args.model,
                        timeout=args.timeout,
                        log_dir=log_dir,
                    )

        execution_status = "complete"
        stop_reason = None
        if args.client == "codex":
            attempts, execution_status, stop_reason = run_codex_jobs(
                jobs, runner, concurrency=args.concurrency
            )
        else:
            with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
                attempts = list(pool.map(runner, jobs))
    summary = aggregate(attempts)
    result = {
        "model": args.model,
        "max_turns": args.max_turns if args.client == "claude" else None,
        "product_archive": str(args.product_archive) if args.product_archive else None,
        "skills_available": loaded,
        "plan": plan,
        "execution_status": execution_status,
        "stop_reason": stop_reason,
        "unexecuted_attempts": max(0, plan["runs"] - len(attempts)),
        "attempts": attempts,
        "summary": summary,
    }
    if args.client == "codex":
        result["client"] = "codex"
        args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if execution_status != "complete":
        print(
            f"Codex run stopped: status={execution_status} reason={stop_reason} "
            f"planned={plan['runs']} recorded={len(attempts)} "
            f"unexecuted={result['unexecuted_attempts']}",
            file=sys.stderr,
        )
        return 2
    failed = [s for s in summary if s["verdict"] != "pass"]
    print(f"queries={len(summary)} not_passed={len(failed)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
