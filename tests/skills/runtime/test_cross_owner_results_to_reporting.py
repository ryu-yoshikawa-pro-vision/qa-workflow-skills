"""G／H／Iの実結果をJ（test-reporting）の集計へ渡す横断契約。

Gは実runnerを起動して得たmanifest、HはそのmanifestをGの投影経由で`project_activity()`へ
渡したActivity、Iは検証済みSessionから、それぞれ`reporting_records()`でrecordを作り、
Jの実`build_snapshot()`へ渡す。手書きのrecordは使わない。
"""

from __future__ import annotations

import sys
import unittest
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests" / "skills" / "runtime"))

import test_cross_owner_exploration_to_defect as i_fixture  # noqa: E402
import test_pr32_test_reporting as j_fixture  # noqa: E402
import test_testware_regression_handoff as gh_fixture  # noqa: E402

contract = gh_fixture.contract
regression = gh_fixture.regression
exploratory = i_fixture.exploratory
reporting = j_fixture.reporting

UNIT_REF = "tests/sample.test.ts::suite > one"


_BASE = gh_fixture.TestwareRegressionHandoffTests


class ResultsToReportingTests(unittest.TestCase):
    # 実runner起動のhelperだけを借用し、既存の個別テストは継承しない。
    setUp = _BASE.setUp
    plan = _BASE.plan
    call = _BASE.call
    playwright_plan = gh_fixture.runner_tests.ActualRunnerTests.playwright_plan
    vitest_plan = _BASE.vitest_plan
    run_with_route = _BASE.run_with_route

    def run_manifest(self, **kwargs) -> dict:
        code, _, artifact = self.call(self.vitest_plan(**kwargs))
        self.assertIn(code, {0, 1})
        return artifact

    def plan_for(
        self, source_id: str, kind: str, unit: str, refs: list[str], build, env
    ):
        return {
            "plan": {
                "plan_ref": "plan:cross-owner",
                "plan_revision": "p1",
                "approval_state": "approved",
                "scope_ref": "scope:sample",
                "build_ref": build,
                "environment_ref": env,
                "planned_sources": [
                    {
                        "source_id": source_id,
                        "owner_skill": "owner",
                        "kind": kind,
                        "unit": unit,
                        "expected_refs": refs,
                    }
                ],
                "exit_criteria": [],
            },
            "current_source_revisions": {source_id: self.sha},
            "current_plan_revision": "p1",
        }

    def snapshot(self, source_id, kind, unit, refs, records, build, env):
        value = self.plan_for(source_id, kind, unit, refs, build, env)
        value["retrievals"] = [
            j_fixture.retrieval(source_id, records, revision=self.sha)
        ]
        return reporting.build_snapshot(value)

    # --- G -------------------------------------------------------------
    def test_real_runner_results_are_counted_by_unit(self) -> None:
        manifest = self.run_manifest()
        projected = contract.reporting_records(manifest)
        record = projected["records"][0]
        self.assertEqual(record["unit"], "test")
        self.assertEqual(record["unit_ref"], UNIT_REF)
        self.assertEqual(record["state"], "PASS")
        self.assertTrue(record["result_finalized"])
        snap = self.snapshot(
            "api",
            "component",
            "test",
            [UNIT_REF],
            projected["records"],
            record["build_ref"],
            record["environment_ref"],
        )
        source = next(s for s in snap["sources"] if s["source_id"] == "api")
        self.assertTrue(source["complete"], source)
        self.assertEqual(source["counts"], {"PASS": 1})

    def test_playwright_projects_stay_distinct_even_without_report(self) -> None:
        plan = self.playwright_plan(("api-one", "api:two", "default"))
        plan["fixture_only"] = False
        base = "tests/contracts/api.spec.ts::returns contract body"
        refs = [f"project:api-one::{base}", f"project:api%3Atwo::{base}", base]
        for missing in (False, True):
            with self.subTest(missing=missing):
                if missing:
                    plan["argv"] = plan["reviewed_argv"] = [
                        sys.executable,
                        "-c",
                        "pass",
                    ]
                code, _, artifact = self.call(plan)
                self.assertEqual(code, int(missing))
                rows = contract.reporting_records(artifact)["records"]
                self.assertEqual([r["unit_ref"] for r in rows], refs)
                self.assertEqual(
                    {r["state"] for r in rows}, {"判定不能" if missing else "PASS"}
                )
                self.assertEqual(len({r["result_ref"] for r in rows}), 3)
                source = self.snapshot(
                    "api",
                    "api",
                    "test",
                    refs,
                    rows,
                    artifact["build_revision"],
                    artifact["environment_ref"],
                )["sources"][0]
                self.assertEqual(source["retrieved_total"], 3)
                self.assertTrue(source["closure"]["population_complete"], source)
                self.assertEqual(source["complete"], not missing)

    def test_playwright_logical_results_drive_failure_gate(self) -> None:
        outcomes = {
            "failure": ("passed", "unexpected", ["failed", "failed"]),
            "timeout": ("passed", "unexpected", ["timedOut"]),
            "unexpected-pass": ("failed", "unexpected", ["passed"]),
            "pass": ("passed", "expected", ["passed"]),
            "known-failure": ("failed", "expected", ["failed"]),
            "retry": ("passed", "flaky", ["failed", "passed"]),
            "skip": ("skipped", "skipped", ["skipped"]),
        }
        plan = self.playwright_plan(outcomes=outcomes, exit_code=1)
        plan["fixture_only"] = False
        code, _, manifest = self.call(plan)
        self.assertEqual((code, manifest["outcome"]), (1, "runner_fail"))
        original = deepcopy(manifest)
        records = contract.reporting_records(manifest)["records"]
        self.assertEqual(manifest, original)
        self.assert_skip_handoff(
            manifest, ["FAIL", "FAIL", "FAIL", "PASS", "判定不能", "判定不能", "SKIP"]
        )
        refs = [
            f"project:{name}::tests/contracts/api.spec.ts::returns contract body"
            for name in outcomes
        ]
        data = self.plan_for(
            "api",
            "api",
            "test",
            refs,
            manifest["build_revision"],
            manifest["environment_ref"],
        )
        data["retrievals"] = [j_fixture.retrieval("api", records, revision=self.sha)]
        data["plan"]["exit_criteria"] = [
            {
                "criterion_id": "zero-failures",
                "metric": "fail_count",
                "operator": "==",
                "threshold": 0,
                "source_ids": ["api"],
            }
        ]
        snap = reporting.build_snapshot(data)
        self.assertTrue(snap["sources"][0]["complete"])
        self.assertEqual(snap["exit_criteria"][0]["value"], 3)
        self.assertEqual(snap["exit_judgement"], "unsatisfied")

    def test_timeout_and_fixture_results_never_become_pass(self) -> None:
        plan = self.vitest_plan(sleep=3)
        plan["timeout_seconds"] = 1
        code, _, timed_out = self.call(plan)
        self.assertEqual(code, 1)
        for manifest in (timed_out, self.fixture_manifest()):
            with self.subTest(outcome=manifest["outcome"]):
                records = contract.reporting_records(manifest)["records"]
                self.assertNotIn("PASS", {r["state"] for r in records})
                self.assertFalse(any(r["result_finalized"] for r in records))
                snap = self.snapshot(
                    "api",
                    "component",
                    "test",
                    [UNIT_REF],
                    records,
                    records[0]["build_ref"],
                    records[0]["environment_ref"],
                )
                self.assertFalse(snap["overall"]["complete"])

    def fixture_manifest(self) -> dict:
        plan = self.vitest_plan()
        plan["fixture_only"] = True
        code, _, manifest = self.call(plan)
        self.assertEqual(code, 0)
        return manifest

    def test_unplanned_unit_is_not_counted_as_planned(self) -> None:
        manifest = self.run_manifest()
        records = contract.reporting_records(manifest)["records"]
        snap = self.snapshot(
            "api",
            "component",
            "test",
            ["tests/other.test.ts::suite > two"],
            records,
            records[0]["build_ref"],
            records[0]["environment_ref"],
        )
        self.assertFalse(snap["overall"]["complete"])

    # --- H -------------------------------------------------------------
    def test_regression_activity_results_reach_the_report(self) -> None:
        manifest = self.run_manifest()
        projected, activity = self.run_with_route(manifest)
        self.assertEqual(activity["activity_state"], "完了")
        out = regression.reporting_records(
            activity,
            build_ref=manifest["build_revision"],
            environment_ref=manifest["environment_ref"],
            source_revision=self.sha,
        )
        self.assertEqual(out["status"], "ready", out)
        record = out["records"][0]
        # Activityの「完了」は結果ではなく、元のrunner結果（runner_pass）がPASSになる。
        self.assertEqual(record["unit"], "tc_route")
        self.assertEqual(record["state"], "PASS")
        snap = self.snapshot(
            "regression",
            "regression",
            "tc_route",
            [record["unit_ref"]],
            out["records"],
            manifest["build_revision"],
            manifest["environment_ref"],
        )
        source = next(s for s in snap["sources"] if s["source_id"] == "regression")
        self.assertTrue(source["complete"], source)

    def assert_skip_handoff(self, artifact, states):
        # 回収成功・個別実績と、選択集合全体の実行確認は別。
        rows = contract.reporting_records(artifact)["records"]
        self.assertEqual([r["state"] for r in rows], states)
        self.assertTrue(all(r["result_finalized"] for r in rows))
        projected, activity = self.run_with_route(artifact)
        source = projected["source_execution"]
        self.assertTrue(source["raw_capture_complete"])
        self.assertEqual(source["source_result"], artifact["outcome"])
        self.assertTrue(source["attempt_ref"])
        self.assertFalse(source["actual_start_confirmed"])
        self.assertFalse(source["result_finalized"])
        self.assertNotEqual(activity["activity_state"], "完了")
        self.assertEqual(activity["counts"]["executed_tc_count"], 0)
        route = regression.reporting_records(
            activity,
            build_ref=artifact["build_revision"],
            environment_ref=artifact["environment_ref"],
            source_revision=self.sha,
        )["records"][0]
        self.assertEqual(route["state"], "未実行")
        self.assertFalse(route["result_finalized"])

    def test_skips_are_not_a_regression_pass(self) -> None:
        plan = self.playwright_plan(skipped=True)
        plan["fixture_only"] = False
        code, _, artifact = self.call(plan)
        self.assertEqual(code, 0)
        self.assert_skip_handoff(artifact, ["SKIP"])
        for status in ("pending", "disabled", "todo"):
            with self.subTest(status=status):
                report = deepcopy(gh_fixture.REPORT)
                report["numPassedTests"] = 0
                report["numTodoTests" if status == "todo" else "numPendingTests"] = 1
                report["testResults"][0]["assertionResults"][0]["status"] = status
                self.assert_skip_handoff(self.run_manifest(report=report), ["SKIP"])

    def test_mixed_skip_keeps_real_results_but_not_a_complete_route(self) -> None:
        for failed in (False, True):
            with self.subTest(failed=failed):
                report = deepcopy(gh_fixture.REPORT)
                report.update(numTotalTests=2, numTodoTests=1)
                suite = report["testResults"][0]
                if failed:
                    report.update(success=False, numPassedTests=0, numFailedTests=1)
                    suite["status"] = suite["assertionResults"][0]["status"] = "failed"
                suite["assertionResults"].append(
                    {"ancestorTitles": ["suite"], "title": "two", "status": "todo"}
                )
                plan = self.vitest_plan(report=report, exit_code=int(failed))
                plan["selected"].append(
                    {"path": "tests/sample.test.ts", "title_path": ["suite", "two"]}
                )
                code, _, artifact = self.call(plan)
                self.assertEqual(code, int(failed))
                self.assertEqual(
                    artifact["outcome"], "runner_fail" if failed else "runner_pass"
                )
                state = "FAIL" if failed else "PASS"
                self.assert_skip_handoff(artifact, [state, "SKIP"])
                source = self.snapshot(
                    "api",
                    "component",
                    "test",
                    [UNIT_REF, "tests/sample.test.ts::suite > two"],
                    contract.reporting_records(artifact)["records"],
                    artifact["build_revision"],
                    artifact["environment_ref"],
                )["sources"][0]
                self.assertEqual(source["counts"], {state: 1, "SKIP": 1})
                self.assertEqual(source["executed_rate"], 0.5)

    def test_regression_unexecuted_and_blocked_routes_are_not_pass(self) -> None:
        plan = self.vitest_plan(sleep=3)
        plan["timeout_seconds"] = 1
        code, _, timed_out = self.call(plan)
        self.assertEqual(code, 1)
        _, activity = self.run_with_route(timed_out)
        out = regression.reporting_records(
            activity,
            build_ref=timed_out["build_revision"],
            environment_ref=timed_out["environment_ref"],
            source_revision=self.sha,
        )
        self.assertNotIn("PASS", {r["state"] for r in out["records"]})
        self.assertFalse(any(r["result_finalized"] for r in out["records"]))
        missing = regression.reporting_records(
            activity, build_ref="", environment_ref="", source_revision=None
        )
        self.assertEqual(missing["reason"], "build_and_environment_required")

    # --- I -------------------------------------------------------------
    def test_exploration_session_is_reported_but_never_as_pass_or_fail(self) -> None:
        session = i_fixture.session()
        out = exploratory.reporting_records(
            session,
            session_revision=i_fixture.SESSION_REVISION,
            target_snapshot=i_fixture.TARGET,
            environment_conditions=i_fixture.ENVIRONMENT,
            executed_at=datetime(2026, 11, 13, tzinfo=timezone.utc).isoformat(),
        )
        self.assertEqual(out["status"], "ready", out)
        record = out["records"][0]
        self.assertEqual(record["state"], "判定不能")
        snap = self.snapshot(
            "explore",
            "exploration",
            "session",
            [record["unit_ref"]],
            out["records"],
            record["build_ref"],
            record["environment_ref"],
        )
        source = next(s for s in snap["sources"] if s["source_id"] == "explore")
        self.assertEqual(source["counts"], {"判定不能": 1})
        self.assertEqual(source["counts"].get("PASS", 0), 0)

    def test_session_with_other_environment_is_rejected(self) -> None:
        out = exploratory.reporting_records(
            i_fixture.session(),
            session_revision=i_fixture.SESSION_REVISION,
            target_snapshot=i_fixture.TARGET,
            environment_conditions={"origin": "https://other.example.test"},
        )
        self.assertEqual(out["reason"], "charter_snapshot_identity_mismatch")


# 借用元のテストclassを、このmoduleのloader対象から外す。
del _BASE

if __name__ == "__main__":
    unittest.main()
