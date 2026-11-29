from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from scripts.skills.evals.trigger import run

INIT = json.dumps({"type": "system", "subtype": "init", "model": "claude-haiku-5-5"})


def assistant(*blocks: dict) -> str:
    return json.dumps({"type": "assistant", "message": {"content": list(blocks)}})


def skill_call(name: str) -> dict:
    return {"type": "tool_use", "name": "Skill", "input": {"skill": name}}


def result(subtype: str = "error_max_turns", is_error: bool = True) -> str:
    return json.dumps({"type": "result", "subtype": subtype, "is_error": is_error})


def stream(*lines: str) -> str:
    return "\n".join(lines)


def attempt(
    query_id: str, should: bool, triggered: bool, status: str = "valid"
) -> dict:
    return {
        "query_id": query_id,
        "skill": "defect-management",
        "should_trigger": should,
        "status": status,
        "invoked_skills": ["defect-management"] if triggered else [],
        "target_triggered": triggered,
    }


class ObservationTests(unittest.TestCase):
    def test_loaded_skills_come_from_the_skill_tool_call_not_from_text(self) -> None:
        text_only = assistant({"type": "text", "text": "I would use defect-management"})
        called = assistant(
            {"type": "text", "text": "ok"},
            skill_call("defect-management"),
            {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}},
        )
        self.assertEqual(run.invoked_skills(stream(INIT, text_only, result())), [])
        self.assertEqual(
            run.invoked_skills(stream(INIT, called, result())), ["defect-management"]
        )
        self.assertEqual(run.invoked_skills("not json\n{broken"), [])

    def test_attempts_without_a_finished_observation_are_invalid(self) -> None:
        ok = stream(INIT, assistant(skill_call("x")), result())
        self.assertEqual(
            run.classify_attempt(ok, timed_out=False, returncode=1), "valid"
        )
        self.assertEqual(
            run.classify_attempt(ok, timed_out=True, returncode=None), "invalid_timeout"
        )
        self.assertEqual(
            run.classify_attempt(stream(INIT), timed_out=False, returncode=1),
            "invalid_no_result",
        )
        self.assertEqual(
            run.classify_attempt(result(), timed_out=False, returncode=1),
            "invalid_no_result",
        )
        failed = stream(INIT, result("error_during_execution"))
        self.assertEqual(
            run.classify_attempt(failed, timed_out=False, returncode=1), "invalid_error"
        )


class AggregationTests(unittest.TestCase):
    def test_thresholds_are_strict_and_invalid_attempts_are_excluded(self) -> None:
        rows = [
            attempt("p", True, True),
            attempt("p", True, True),
            attempt("p", True, False),
            attempt("n", False, False),
            attempt("n", False, False),
            attempt("n", False, True),
            attempt("tie", True, True),
            attempt("tie", True, False),
        ]
        summary = {s["query_id"]: s for s in run.aggregate(rows)}
        self.assertEqual(summary["p"]["verdict"], "pass")
        self.assertEqual(summary["n"]["verdict"], "pass")
        # 0.5ちょうどは positive でも negative でも合格にしない。
        self.assertEqual(summary["tie"]["verdict"], "fail")

    def test_timeouts_are_not_counted_as_not_triggered(self) -> None:
        rows = [
            attempt("q", True, True),
            attempt("q", True, True),
            attempt("q", True, False, status="invalid_timeout"),
            attempt("q", True, False, status="invalid_timeout"),
        ]
        [row] = run.aggregate(rows)
        self.assertEqual((row["valid_attempts"], row["invalid_attempts"]), (2, 2))
        self.assertEqual(row["trigger_rate"], 1.0)
        self.assertEqual(row["verdict"], "pass")

    def test_too_few_valid_attempts_is_not_a_verdict(self) -> None:
        rows = [attempt("q", True, True)] + [
            attempt("q", True, False, status="invalid_timeout") for _ in range(2)
        ]
        [row] = run.aggregate(rows)
        self.assertEqual(row["verdict"], "insufficient_valid_attempts")
        [empty] = run.aggregate(
            [attempt("e", True, False, status="invalid_timeout") for _ in range(3)]
        )
        self.assertIsNone(empty["trigger_rate"])
        self.assertEqual(empty["verdict"], "insufficient_valid_attempts")

    def test_misfires_of_other_skills_are_reported(self) -> None:
        row = attempt("n", False, False)
        row["invoked_skills"] = ["test-reporting"]
        [summary] = run.aggregate([row, row])
        self.assertEqual(summary["other_skills_loaded"], ["test-reporting"])


class CodexOrchestrationTests(unittest.TestCase):
    @staticmethod
    def jobs() -> list[tuple[dict, int]]:
        positive = {"query_id": "positive", "should_trigger": True}
        negative = {"query_id": "negative", "should_trigger": False}
        return [(positive, 1), (negative, 1), (positive, 2), (negative, 2)]

    def test_invalid_representative_stops_before_remaining_queries(self) -> None:
        jobs = self.jobs()
        called: list[str] = []

        def runner(job: tuple[dict, int]) -> dict:
            query_id = job[0]["query_id"]
            called.append(query_id)
            return {
                "query_id": query_id,
                "status": "invalid_no_result" if query_id == "positive" else "valid",
            }

        attempts, status, reason = run.run_codex_jobs(jobs, runner, concurrency=2)

        self.assertEqual(called, ["positive"])
        self.assertEqual(len(attempts), 1)
        self.assertEqual(status, "aborted_preflight")
        self.assertEqual(reason, "invalid_no_result")

    def test_out_of_workspace_failure_stops_later_batches(self) -> None:
        jobs = self.jobs() + [({"query_id": "later", "should_trigger": True}, 1)]
        called: list[str] = []

        def runner(job: tuple[dict, int]) -> dict:
            query_id = job[0]["query_id"]
            called.append(query_id)
            status = (
                "invalid_out_of_workspace"
                if query_id == "positive" and job[1] == 2
                else "valid"
            )
            return {"query_id": query_id, "status": status}

        attempts, status, reason = run.run_codex_jobs(jobs, runner, concurrency=2)

        self.assertEqual(called[:2], ["positive", "negative"])
        self.assertEqual(len(called), 4)
        self.assertEqual(len(attempts), 4)
        self.assertEqual(status, "aborted_environment_or_scope")
        self.assertEqual(reason, "invalid_out_of_workspace")

    def test_repeated_same_invalid_status_stops_later_batches(self) -> None:
        jobs = self.jobs() + [({"query_id": "later", "should_trigger": True}, 1)]
        called: list[str] = []

        def runner(job: tuple[dict, int]) -> dict:
            query_id, attempt_number = job[0]["query_id"], job[1]
            called.append(query_id)
            status = "invalid_timeout" if attempt_number == 2 else "valid"
            return {"query_id": query_id, "status": status}

        attempts, status, reason = run.run_codex_jobs(jobs, runner, concurrency=2)

        self.assertEqual(len(called), 4)
        self.assertNotIn("later", called)
        self.assertEqual(len(attempts), 4)
        self.assertEqual(status, "aborted_repeated_invalid")
        self.assertEqual(reason, "invalid_timeout")

    def test_aborted_run_records_unexecuted_attempt_count(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            skill = root / "skills" / "example"
            trigger = skill / "evals" / "trigger"
            trigger.mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: example\n---\n")
            (trigger / "validation_queries.json").write_text(
                json.dumps(
                    [
                        {"query": "positive", "should_trigger": True},
                        {"query": "negative", "should_trigger": False},
                    ]
                ),
                encoding="utf-8",
            )
            output = root / "result.json"
            argv = [
                "run.py",
                "--skills",
                "example",
                "--skills-root",
                str(root / "skills"),
                "--client",
                "codex",
                "--queries-per-class",
                "1",
                "--repeat",
                "1",
                "--out",
                str(output),
            ]
            invalid = {
                "query_id": "example:validation:pos:0",
                "skill": "example",
                "should_trigger": True,
                "attempt": 1,
                "status": "invalid_no_result",
                "invoked_skills": [],
            }
            with (
                mock.patch.object(run.sys, "argv", argv),
                mock.patch.object(run, "run_codex_attempt", return_value=invalid),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(run.main(), 2)

            result = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(result["execution_status"], "aborted_preflight")
            self.assertEqual(result["plan"]["runs"], 2)
            self.assertEqual(len(result["attempts"]), 1)
            self.assertEqual(result["unexecuted_attempts"], 1)


class SelectionAndIsolationTests(unittest.TestCase):
    def test_queries_are_selected_by_class_in_file_order(self) -> None:
        picked = run.select_queries(["defect-management"], 2)
        self.assertEqual(
            [(p["should_trigger"]) for p in picked], [True, True, False, False]
        )
        self.assertEqual(len({p["query_id"] for p in picked}), 4)
        rows = json.loads(
            (
                run.SKILLS_ROOT
                / "defect-management"
                / "evals"
                / "trigger"
                / "validation_queries.json"
            ).read_text(encoding="utf-8")
        )
        positives = [r["query"] for r in rows if r["should_trigger"]][:2]
        self.assertEqual([p["query"] for p in picked[:2]], positives)

    def test_estimate_counts_runs(self) -> None:
        plan = run.estimate([{}] * 8, 3, 4)
        self.assertEqual((plan["queries"], plan["runs"]), (8, 24))

    def test_estimate_accepts_an_alternate_skill_snapshot_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "skills"
            skill = root / "defect-management"
            (skill / "evals" / "trigger").mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: defect-management\n---\n")
            queries = [
                {"query": "positive", "should_trigger": True},
                {"query": "negative", "should_trigger": False},
            ]
            (skill / "evals" / "trigger" / "validation_queries.json").write_text(
                json.dumps(queries), encoding="utf-8"
            )
            output = io.StringIO()
            argv = [
                "run.py",
                "--skills",
                "defect-management",
                "--skills-root",
                str(root),
                "--client",
                "codex",
                "--queries-per-class",
                "1",
                "--estimate",
            ]
            with mock.patch.object(run.sys, "argv", argv), redirect_stdout(output):
                self.assertEqual(run.main(), 0)
            self.assertEqual(json.loads(output.getvalue())["queries"], 2)

    def test_every_repository_skill_is_available_without_eval_data(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            names = run.build_workspace(Path(temp))
            root = Path(temp) / ".claude" / "skills"
            self.assertEqual(names, run.repository_skills())
            self.assertTrue(all((root / n / "SKILL.md").is_file() for n in names))
            self.assertFalse(any((root / n / "evals").exists() for n in names))
            codex_names = run.build_workspace(Path(temp), client="codex")
            codex_root = Path(temp) / ".agents" / "skills"
            self.assertEqual(codex_names, names)
            self.assertTrue(all((codex_root / n / "SKILL.md").is_file() for n in names))
            self.assertFalse(any((codex_root / n / "evals").exists() for n in names))
            self.assertFalse((Path(temp) / "CLAUDE.md").exists())

    def test_attempt_workspaces_are_independent_copies(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            template = root / "template"
            skill = template / ".agents" / "skills" / "example" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("original\n", encoding="utf-8")
            product = template / "product"
            product.mkdir(parents=True)
            (product / "source.txt").write_text("source\n", encoding="utf-8")
            (root / "first").mkdir()
            (root / "second").mkdir()

            first = run.make_attempt_workspace(template, root / "first")
            second = run.make_attempt_workspace(template, root / "second")
            (first / ".agents" / "skills" / "example" / "SKILL.md").write_text(
                "changed\n", encoding="utf-8"
            )

            self.assertEqual(
                (second / ".agents" / "skills" / "example" / "SKILL.md").read_text(
                    encoding="utf-8"
                ),
                "original\n",
            )
            self.assertEqual(
                (second / "product" / "source.txt").read_text(encoding="utf-8"),
                "source\n",
            )
            self.assertEqual(skill.read_text(encoding="utf-8"), "original\n")

    def test_parent_session_variables_and_user_config_do_not_leak(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"CLAUDECODE": "1", "CLAUDE_CODE_SESSION_ID": "x", "KEEP_ME": "yes"},
        ):
            env = run.clean_environment(Path("/isolated"))
        self.assertNotIn("CLAUDECODE", env)
        self.assertNotIn("CLAUDE_CODE_SESSION_ID", env)
        self.assertEqual(env["KEEP_ME"], "yes")
        self.assertEqual(env["CLAUDE_CONFIG_DIR"], "/isolated")

    def test_config_dir_links_credentials_without_copying_them(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            credentials = Path(temp) / "credentials.json"
            credentials.write_text("{}", encoding="utf-8")
            config = run.make_config_dir(Path(temp) / "base", credentials)
            link = config / ".credentials.json"
            self.assertTrue(link.is_symlink())
            self.assertEqual(os.readlink(link), str(credentials))
            self.assertEqual([p.name for p in config.iterdir()], [".credentials.json"])


class EarlyStopTests(unittest.TestCase):
    def test_decision_is_the_first_skill_call_in_a_line(self) -> None:
        called = assistant(
            {"type": "text", "text": "ok"},
            skill_call("defect-management"),
            skill_call("other"),
        )
        self.assertEqual(run.skill_call_in_line(called), "defect-management")

    def test_lines_without_a_skill_call_do_not_stop_the_run(self) -> None:
        bash = assistant({"type": "tool_use", "name": "Bash", "input": {}})
        text = assistant({"type": "text", "text": "Skill defect-management"})
        for line in (INIT, bash, text, result(), "not json"):
            self.assertIsNone(run.skill_call_in_line(line))


def read_call(path: str) -> dict:
    return {"type": "tool_use", "name": "Read", "input": {"file_path": path}}


class SkillMdReadTests(unittest.TestCase):
    def test_reading_a_skill_md_loads_that_skill(self) -> None:
        line = assistant(
            read_call("/work/.claude/skills/feature-analysis/SKILL.md"),
        )
        self.assertEqual(
            run.skill_loads_in_line(line), [("feature-analysis", "read_skill_md")]
        )
        self.assertEqual(run.skill_call_in_line(line), "feature-analysis")

    def test_other_files_of_a_skill_or_other_paths_are_not_loads(self) -> None:
        for path in (
            "/work/.claude/skills/feature-analysis/references/guidance.md",
            "/work/product/SKILL.md",
            "/work/.claude/skills/feature-analysis/nested/SKILL.md",
            "/work/.claude/skills/SKILL.md",
        ):
            self.assertEqual(run.skill_loads_in_line(assistant(read_call(path))), [])

    def test_both_methods_are_reported_in_order(self) -> None:
        text = stream(
            INIT,
            assistant(read_call("/w/.claude/skills/a/SKILL.md")),
            assistant(skill_call("b")),
        )
        self.assertEqual(
            run.skill_loads(text), [("a", "read_skill_md"), ("b", "skill_tool")]
        )


class CodexObservationTests(unittest.TestCase):
    @staticmethod
    def completed_read(
        command: str, exit_code: int = 0, aggregated_output: str = ""
    ) -> dict:
        return {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "command": command,
                "exit_code": exit_code,
                "aggregated_output": aggregated_output,
            },
        }

    def test_exact_skill_markdown_read_counts_if_a_later_shell_command_fails(
        self,
    ) -> None:
        command = (
            '/bin/bash -lc "cat /tmp/work/.agents/skills/feature-analysis/SKILL.md '
            '&& rg --files /tmp/work/no-matches"'
        )
        output = "---\nname: feature-analysis\ndescription: inspect changes\n---\n"
        event = self.completed_read(command, 1, output)
        self.assertEqual(
            run.codex_skill_loads_in_event(event),
            [("feature-analysis", "read_skill_md")],
        )

    def test_failed_exact_skill_read_without_frontmatter_is_not_a_load(self) -> None:
        command = (
            '/bin/bash -lc "cat /tmp/work/.agents/skills/feature-analysis/SKILL.md '
            '&& rg --files /tmp/work/no-matches"'
        )
        self.assertEqual(
            run.codex_skill_loads_in_event(
                self.completed_read(
                    command,
                    1,
                    "cat: SKILL.md: No such file or directory\n",
                )
            ),
            [],
        )
        for unrelated in (
            "cat /tmp/work/.agents/skills/feature-analysis/references/guidance.md",
            "rg --files /tmp/work/.agents/skills/feature-analysis/SKILL.md",
            "cat /tmp/work/product/SKILL.md",
            "cat /tmp/work/.agents/skills/feature-analysis/nested/SKILL.md",
        ):
            self.assertEqual(
                run.codex_skill_loads_in_event(self.completed_read(unrelated)), []
            )

    def test_early_skill_read_is_valid_but_no_trigger_requires_completed_turn(
        self,
    ) -> None:
        started = json.dumps({"type": "thread.started"})
        loaded = json.dumps(
            self.completed_read(
                "cat /tmp/work/.agents/skills/feature-analysis/SKILL.md"
            )
        )
        completed = json.dumps({"type": "turn.completed"})
        self.assertEqual(
            run.classify_codex_attempt(
                stream(started, loaded),
                timed_out=False,
                returncode=-9,
                early_skill=True,
            ),
            "valid",
        )
        self.assertEqual(
            run.classify_codex_attempt(
                stream(started, completed), timed_out=False, returncode=0
            ),
            "valid",
        )
        self.assertEqual(
            run.classify_codex_attempt(started, timed_out=False, returncode=0),
            "invalid_no_result",
        )
        self.assertEqual(
            run.classify_codex_attempt(stream(started), timed_out=True, returncode=-9),
            "invalid_timeout",
        )
        self.assertEqual(
            run.classify_codex_attempt(
                stream(started, json.dumps({"type": "turn.failed"})),
                timed_out=False,
                returncode=1,
            ),
            "invalid_error",
        )

    def test_web_search_invalidates_repository_only_attempt(self) -> None:
        started = json.dumps({"type": "thread.started"})
        search = json.dumps(
            {
                "type": "item.started",
                "item": {"type": "web_search", "query": "external query"},
            }
        )
        completed = json.dumps({"type": "turn.completed"})
        self.assertEqual(
            run.classify_codex_attempt(
                stream(started, search, completed),
                timed_out=False,
                returncode=0,
            ),
            "invalid_external_tool",
        )

    def test_external_mcp_invalidates_but_codex_inventory_does_not(self) -> None:
        started = json.dumps({"type": "thread.started"})
        completed = json.dumps({"type": "turn.completed"})

        def mcp(server: str) -> str:
            return json.dumps(
                {
                    "type": "item.started",
                    "item": {
                        "type": "mcp_tool_call",
                        "server": server,
                        "tool": "list_resources",
                    },
                }
            )

        for server, expected in (
            ("codex_apps", "invalid_external_tool"),
            (None, "invalid_external_tool"),
            ("codex", "valid"),
        ):
            with self.subTest(server=server):
                event = json.loads(mcp(server))
                if server is None:
                    del event["item"]["server"]
                self.assertEqual(
                    run.classify_codex_attempt(
                        stream(started, json.dumps(event), completed),
                        timed_out=False,
                        returncode=0,
                    ),
                    expected,
                )

    def test_outside_workspace_paths_are_rejected_but_workspace_paths_are_allowed(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workdir = Path(temporary) / "attempt" / "workspace"
            workdir.mkdir(parents=True)
            inside = {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": (
                        f"/bin/bash -lc 'cat {workdir}/.agents/skills/example/SKILL.md'"
                    ),
                },
            }
            system_command = {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "/bin/bash -lc '/usr/bin/rg --files .'",
                },
            }
            glob_pattern = {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "/bin/bash -lc \"rg --files -g '!/.git'\"",
                },
            }
            outside = {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "/bin/bash -lc 'cat /tmp/shared/fixture.json'",
                },
            }
            parent = {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "/bin/bash -lc 'find ../../other-repo -type f'",
                },
            }
            home = {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "/bin/bash -lc 'cat ~/.codex/skills/private/SKILL.md'",
                },
            }
            outside_cwd = {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "pwd",
                    "cwd": "/tmp/shared",
                },
            }

            self.assertFalse(run.codex_command_uses_outside_workspace(inside, workdir))
            self.assertFalse(
                run.codex_command_uses_outside_workspace(system_command, workdir)
            )
            self.assertFalse(
                run.codex_command_uses_outside_workspace(glob_pattern, workdir)
            )
            for event in (outside, parent, home, outside_cwd):
                with self.subTest(command=event["item"]["command"]):
                    self.assertTrue(
                        run.codex_command_uses_outside_workspace(event, workdir)
                    )

    def test_outside_workspace_attempt_status_is_invalid(self) -> None:
        started = json.dumps({"type": "thread.started"})
        completed = json.dumps({"type": "turn.completed"})
        self.assertEqual(
            run.classify_codex_attempt(
                stream(started, completed),
                timed_out=False,
                returncode=0,
                outside_workspace=True,
            ),
            "invalid_out_of_workspace",
        )

    def test_parent_session_identity_is_removed(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "CODEX_SESSION_ID": "parent-session",
                "CODEX_THREAD_ID": "parent-thread",
                "CODEX_TOOL_CALL_ID": "parent-tool",
                "KEEP_ME": "yes",
            },
        ):
            env = run.clean_codex_environment()
        for name in ("CODEX_SESSION_ID", "CODEX_THREAD_ID", "CODEX_TOOL_CALL_ID"):
            self.assertNotIn(name, env)

    def test_codex_start_failure_is_invalid_and_preserves_empty_logs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workdir = Path(temporary) / "workspace"
            workdir.mkdir()
            with mock.patch.object(
                run.subprocess, "Popen", side_effect=FileNotFoundError("codex missing")
            ):
                result = run.run_codex_attempt(
                    {
                        "query_id": "example:validation:pos:0",
                        "skill": "example",
                        "should_trigger": True,
                        "query": "Run the representative query.",
                    },
                    1,
                    workdir=workdir,
                    model="gpt-6-luna",
                    timeout=30,
                    log_dir=Path(temporary) / "logs",
                )

            event_log = Path(result["event_log_ref"])
            stderr_log = Path(result["stderr_ref"])
            self.assertEqual(result["status"], "invalid_no_result")
            self.assertEqual(event_log.read_text(encoding="utf-8"), "")
            self.assertIn("codex missing", stderr_log.read_text(encoding="utf-8"))
            self.assertEqual(
                result["event_log_sha256"], hashlib.sha256(b"").hexdigest()
            )

    def test_early_skill_read_terminates_and_reaps_codex_process(self) -> None:
        started = json.dumps({"type": "thread.started"})

        class FakeProcess:
            pid = 2**30

            def __init__(self) -> None:
                self.stdin = io.StringIO()
                self.stdout = io.StringIO()
                self.returncode = None
                self.killed = False
                self.waited = False

            def kill(self) -> None:
                self.killed = True
                self.returncode = -9

            def poll(self) -> int | None:
                return self.returncode

            def wait(self, timeout: int | None = None) -> int:
                self.waited = True
                return self.returncode or 0

        process = FakeProcess()
        with (
            tempfile.TemporaryDirectory() as temporary,
            mock.patch.object(run.subprocess, "Popen", return_value=process) as popen,
        ):
            workdir = Path(temporary) / "workspace"
            workdir.mkdir()
            event = json.dumps(
                self.completed_read(
                    f"cat {workdir}/.agents/skills/test-case-design/SKILL.md"
                )
            )
            process.stdout = io.StringIO(started + "\n" + event + "\n")
            result = run.run_codex_attempt(
                {
                    "query_id": "test-case-design:validation:pos:0",
                    "skill": "test-case-design",
                    "should_trigger": True,
                    "query": "Use test-case-design.",
                },
                1,
                workdir=workdir,
                model="gpt-6-luna",
                timeout=30,
                log_dir=Path(temporary) / "logs",
            )

        command = popen.call_args.args[0]
        self.assertEqual(command[command.index("--disable") + 1], "apps")
        self.assertIn("mcp_servers={}", command)
        self.assertIn('web_search="disabled"', command)
        self.assertNotIn("web_search_request", command)
        self.assertIn("--ignore-user-config", command)
        self.assertEqual(command[command.index("--sandbox") + 1], "workspace-write")
        env = popen.call_args.kwargs["env"]
        for name in ("CODEX_SESSION_ID", "CODEX_THREAD_ID", "CODEX_TOOL_CALL_ID"):
            self.assertNotIn(name, env)
        self.assertTrue(process.killed)
        self.assertTrue(process.waited)
        self.assertEqual(result["status"], "valid")
        self.assertEqual(result["invoked_skills"], ["test-case-design"])

    def test_outside_workspace_command_stops_before_later_skill_result(self) -> None:
        started = json.dumps({"type": "thread.started"})
        external = json.dumps(
            {
                "type": "item.started",
                "item": {
                    "type": "command_execution",
                    "command": "/bin/bash -lc 'cat /tmp/shared/fixture.json'",
                },
            }
        )
        later_skill_read = json.dumps(
            self.completed_read(
                "cat /tmp/work/.agents/skills/test-case-design/SKILL.md"
            )
        )

        class FakeProcess:
            pid = 2**30

            def __init__(self) -> None:
                self.stdin = io.StringIO()
                self.stdout = io.StringIO(
                    "\n".join((started, external, later_skill_read)) + "\n"
                )
                self.returncode = None
                self.killed = False
                self.waited = False

            def kill(self) -> None:
                self.killed = True
                self.returncode = -9

            def poll(self) -> int | None:
                return self.returncode

            def wait(self, timeout: int | None = None) -> int:
                self.waited = True
                return self.returncode or 0

        process = FakeProcess()
        with (
            tempfile.TemporaryDirectory() as temporary,
            mock.patch.object(run.subprocess, "Popen", return_value=process),
        ):
            workdir = Path(temporary) / "workspace"
            workdir.mkdir()
            result = run.run_codex_attempt(
                {
                    "query_id": "test-case-design:validation:pos:0",
                    "skill": "test-case-design",
                    "should_trigger": True,
                    "query": "Use test-case-design.",
                },
                1,
                workdir=workdir,
                model="gpt-6-luna",
                timeout=30,
                log_dir=Path(temporary) / "logs",
            )
            with Path(result["event_log_ref"]).open(encoding="utf-8") as log:
                self.assertEqual(len(log.readlines()), 2)

        self.assertTrue(process.killed)
        self.assertTrue(process.waited)
        self.assertEqual(result["status"], "invalid_out_of_workspace")
        self.assertEqual(result["invoked_skills"], [])
        self.assertFalse(result["target_triggered"])


if __name__ == "__main__":
    unittest.main()
