"""TASK-010 acceptance, paired exhaustive checks and actual HTTP integration.

All generated menu records below are synthetic test fixtures, not collected data.
"""
from copy import deepcopy
import http.client
from http.server import ThreadingHTTPServer
import importlib.util
import itertools
import json
import os
from pathlib import Path
import random
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from services.api import core
from services.api.integrations import Integrations, checked_result
from services.api.optimization import solver
from services.api.optimization.nutrition import nutrition
from services.api.optimization.validation import conditions, validate_plan
from services.api.server import APIHandler


HAS_CP = importlib.util.find_spec("ortools") is not None


def dish(identifier, category="套餐", **updates):
    row = {"id": identifier, "name": "测试菜", "category": category,
           "canteen": "一食堂", "window": "测试窗口", "price_fen": 300,
           "available": True, "spicy": False, "meat": False, "egg": False,
           "mushroom": False, "origin": "demo", "source": "synthetic-test-only"}
    row.update(updates)
    return row


def menu():
    return [dish("rice", "主食", name="米饭", price_fen=200),
            dish("grain", "主食", name="杂粮饭", price_fen=250),
            dish("side", "配菜", name="清炒土豆", price_fen=400),
            dish("protein", "配菜", name="豆腐", price_fen=450),
            dish("veg", "蔬菜", name="青菜", price_fen=250),
            dish("combo", name="测试套餐", price_fen=500)]


class SolverAcceptanceTests(unittest.TestCase):
    def engines(self):
        yield solver.solve_enumeration
        if HAS_CP:
            yield solver.solve_cp_sat

    def assert_valid_result(self, result, payload, rows):
        self.assertIn(result["status"], ("ok", "infeasible", "degraded"))
        self.assertEqual(result["mode"], "rule")
        for key in ("plans", "events", "warnings"):
            self.assertIsInstance(result[key], list)
        self.assertLessEqual(len(result["plans"]), 3)
        self.assertEqual(len({tuple(p["ids"]) for p in result["plans"]}), len(result["plans"]))
        for plan in result["plans"]:
            for validator in (core.validate_plan, validate_plan):
                check = validator(plan["ids"], payload, rows)
                self.assertTrue(check["pass"], check)
                self.assertEqual(check["price_fen"], plan["price_fen"])

    def test_contract_mock_is_accepted_and_authoritative_price_kept(self):
        contract = json.loads(Path("contracts/mock.json").read_text(encoding="utf-8"))
        request, rows = contract["plan"]["request"], contract["menu"]["dishes"]
        for engine in self.engines():
            with self.subTest(engine=engine.__name__):
                result = engine(request, rows)
                self.assertEqual(result["status"], "ok")
                self.assertEqual(result["plans"][0]["price_fen"], 1200)
                self.assert_valid_result(result, request, rows)

    def test_empty_low_budget_missing_slot_and_unknown_canteen_are_proven_infeasible(self):
        for engine in self.engines():
            for payload, rows in (({}, []), ({"budget_fen": 1}, menu()),
                                  ({}, [dish("rice", "主食")]),
                                  ({"canteen": "不存在"}, menu())):
                with self.subTest(engine=engine.__name__, payload=payload, size=len(rows)):
                    result = engine(payload, rows)
                    self.assertEqual(result["status"], "infeasible")
                    self.assertEqual(result["plans"], [])
                    self.assertEqual(result["diagnostics"]["termination"], "optimal")

    def test_no_cross_canteen_three_slot_plate(self):
        rows = [dish("a", "主食"), dish("b", "配菜", canteen="二食堂"), dish("c", "蔬菜")]
        for engine in self.engines():
            self.assertEqual(engine({}, rows)["status"], "infeasible")

    def test_soldout_and_excluded_previous_never_selected(self):
        rows = menu() + [dish("sold", available=False, price_fen=1)]
        payload = {"previous_ids": ["sold", "combo"], "excluded_ids": ["combo"]}
        for engine in self.engines():
            result = engine(payload, rows)
            self.assertEqual(result["status"], "ok")
            self.assert_valid_result(result, payload, rows)
            self.assertTrue(all(not {"sold", "combo"}.intersection(p["ids"]) for p in result["plans"]))

    def test_all_explicit_exclusions_reject_unknown_ingredients(self):
        for pref, tag in (("noEgg", "egg"), ("noMeat", "meat"), ("noMushroom", "mushroom")):
            rows = [dish("unknown", **{tag: None}), dish("contains", **{tag: True}), dish("safe")]
            for engine in self.engines():
                result = engine({"prefs": [pref]}, rows)
                self.assertEqual([p["ids"] for p in result["plans"]], [["safe"]])

    def test_spicy_requires_at_least_one_confirmed_spicy_dish(self):
        rows = [dish("unknown", spicy=None), dish("plain"), dish("hot", spicy=True)]
        for engine in self.engines():
            self.assertEqual([p["ids"] for p in engine({"taste": "spicy"}, rows)["plans"]], [["hot"]])
            self.assertEqual([p["ids"] for p in engine({"taste": "mild"}, rows)["plans"]], [["plain"]])
            self.assertEqual(engine({"taste": "spicy"}, rows[:2])["status"], "infeasible")

    def test_retention_precedes_preference_and_price(self):
        rows = menu()
        payload = {"previous_ids": ["rice", "side"], "goal": "balanced"}
        for engine in self.engines():
            result = engine(payload, rows)
            self.assertEqual(set(result["plans"][0]["ids"]), {"rice", "side", "veg"})
            self.assert_valid_result(result, payload, rows)

    def test_goals_and_price_match_a_objective(self):
        rows = menu()
        for goal in ("strength", "activity", "balanced"):
            request = {"goal": goal}
            baseline = core.plan(request, rows)["plans"][0]
            target = solver.objective(baseline["items"], conditions(request))
            for engine in self.engines():
                result = engine(request, rows)
                self.assertEqual(solver.objective(result["plans"][0]["items"], conditions(request)), target)
                self.assert_valid_result(result, request, rows)
        for engine in self.engines():
            result = engine({}, [dish("expensive", price_fen=601), dish("cheap", price_fen=600)])
            self.assertEqual(result["plans"][0]["ids"], ["cheap"])

    def test_alternatives_are_distinct_with_diversity_when_primary_ties(self):
        rows = [dish(f"{cat}{i}", cat, name=f"{cat}{i}", price_fen=300) for cat in core.CATEGORIES for i in range(3)]
        for engine in self.engines():
            result = engine({}, rows)
            self.assert_valid_result(result, {}, rows)
            self.assertEqual(len(result["plans"]), 3)
            seen = set()
            for plan in result["plans"]:
                self.assertFalse(seen.intersection(plan["ids"]))
                seen.update(plan["ids"])

    def test_inputs_are_unchanged_and_permutation_preserves_top_objective(self):
        request = {"previous_ids": ["rice"], "prefs": ["noEgg"]}
        rows = menu()
        before = deepcopy((request, rows))
        for engine in self.engines():
            a, b = engine(request, rows), engine(request, list(reversed(rows)))
            self.assertEqual(a["diagnostics"]["objectives"][0], b["diagnostics"]["objectives"][0])
            self.assertEqual((request, rows), before)
            a["plans"][0]["items"][0]["name"] = "changed-output"
            self.assertEqual((request, rows), before)

    def test_invalid_request_and_options_are_errors_not_infeasibility(self):
        for engine in self.engines():
            for request in ({"budget_fen": False}, {"taste": []}, {"goal": {}}, {"prefs": "noEgg"}):
                with self.subTest(engine=engine.__name__, request=request), self.assertRaises(ValueError):
                    engine(request, menu())
            for limit in (0, -1, float("inf"), float("nan"), True, 61):
                with self.subTest(limit=limit), self.assertRaises(ValueError):
                    engine({}, menu(), time_limit_s=limit)

    def test_deadline_before_search_is_degraded_not_proven_infeasible(self):
        for engine in self.engines():
            # Deterministic clock fault injection; the menu and algorithms remain real.
            with patch.object(solver.time, "monotonic", side_effect=[0] + [10] * 10):
                result = engine({}, menu(), time_limit_s=1)
            self.assertEqual(result["status"], "degraded")
            self.assertEqual(result["diagnostics"]["termination"], "timeout")
            self.assertEqual(result["plans"], [])

    def test_missing_optional_dependency_uses_checked_enumeration(self):
        with patch.object(solver, "_cp_module", side_effect=ImportError("test double: missing optional dependency")):
            result = solver.solve({"prefs": ["noEgg"]}, menu())
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["diagnostics"]["backend"], "enumeration")
        self.assertEqual(result["events"][0]["status"], "skipped")
        self.assert_valid_result(result, {"prefs": ["noEgg"]}, menu())

    def test_small_seeded_menus_match_exhaustive_oracle(self):
        rng = random.Random(102024)
        for case in range(12):
            rows = [dish(str(i), ("主食", "配菜", "蔬菜", "套餐")[i % 4],
                         name=("杂粮饭", "豆腐", "青菜", "套餐")[i % 4],
                         price_fen=rng.randrange(100, 700), spicy=rng.choice([False, True, None]),
                         egg=rng.choice([False, False, None]), available=rng.choice([True, True, False]),
                         canteen=rng.choice(["一食堂", "二食堂"])) for i in range(8)]
            request = {"budget_fen": rng.randrange(400, 1700), "goal": rng.choice(["balanced", "strength", "activity"]),
                       "taste": rng.choice(["all", "mild", "spicy"]), "prefs": rng.choice([[], ["noEgg"]]),
                       "previous_ids": ["1", "2"], "excluded_ids": ["7"]}
            feasible = []
            # Enumerate every singleton and three-item subset, independently of pools/model.
            for size in (1, 3):
                for items in itertools.combinations(rows, size):
                    if core.validate_plan([d["id"] for d in items], request, rows)["pass"]:
                        feasible.append(solver.objective(items, conditions(request)))
            for engine in self.engines():
                with self.subTest(case=case, engine=engine.__name__):
                    result = engine(request, rows)
                    self.assertEqual(result["status"], "ok" if feasible else "infeasible")
                    if feasible:
                        self.assertEqual(tuple(result["diagnostics"]["objectives"][0]), min(feasible))
                    self.assert_valid_result(result, request, rows)


class NutritionTests(unittest.TestCase):
    def test_demo_templates_reuse_a_values(self):
        rows = menu()[:1] + menu()[3:5]
        self.assertEqual(nutrition(rows), core._nutrition(rows))
        self.assertEqual(nutrition(rows)["method"], "template_demo")
        self.assertEqual(nutrition(rows)["protein"], [13, 29])

    def test_collected_or_mixed_plate_stays_unknown_despite_extra_values(self):
        collected = dish("real", origin="collected", source="synthetic-test-only",
                         nutrition={"protein": [99, 99]}, nutritionBasis="unverified input")
        for rows in ([collected], [dish("demo"), collected]):
            result = nutrition(rows)
            self.assertEqual(result["method"], "unknown")
            self.assertTrue(all(result[key] is None for key in core.NUTRIENTS))


@unittest.skipUnless(HAS_CP, "optional OR-Tools not installed")
class CPStatusTests(unittest.TestCase):
    def test_unknown_is_timeout_and_invalid_model_is_exception(self):
        cp = solver._cp_module()
        for status in (cp.UNKNOWN, cp.MODEL_INVALID):
            engine = SimpleNamespace(parameters=SimpleNamespace(), solve=lambda model: status,
                                     status_name=lambda value: str(value))
            with self.subTest(status=status), patch.object(cp, "CpSolver", return_value=engine):
                if status == cp.MODEL_INVALID:
                    with self.assertRaises(RuntimeError):
                        solver.solve_cp_sat({}, menu())
                else:
                    result = solver.solve_cp_sat({}, menu())
                    self.assertEqual(result["status"], "degraded")
                    self.assertEqual(result["diagnostics"]["termination"], "timeout")

    def test_feasible_incumbent_is_checked_but_marked_not_optimal(self):
        cp = solver._cp_module()
        actual_engine = cp.CpSolver()
        actual_solve = actual_engine.solve

        def feasible(model):
            self.assertEqual(actual_solve(model), cp.OPTIMAL)
            return cp.FEASIBLE

        with patch.object(actual_engine, "solve", side_effect=feasible), patch.object(cp, "CpSolver", return_value=actual_engine):
            result = solver.solve_cp_sat({}, menu())
        self.assertEqual(result["status"], "degraded")
        self.assertEqual(result["diagnostics"]["termination"], "feasible_timeout")
        self.assertTrue(result["plans"])
        self.assertTrue(validate_plan(result["plans"][0]["ids"], {}, menu())["pass"])

    def test_real_tiny_time_limit_is_not_reported_as_proven_infeasible(self):
        result = solver.solve_cp_sat({}, menu(), time_limit_s=1e-9)
        self.assertEqual(result["status"], "degraded")
        self.assertNotEqual(result["status"], "infeasible")


class IntegrationTests(unittest.TestCase):
    def test_a_adapter_accepts_c_result_and_preserves_degraded_status(self):
        rows = menu()
        result = solver.solve_enumeration({}, rows)
        checked = checked_result(result, {}, rows, validator=validate_plan)
        self.assertEqual(checked["status"], "ok")
        result["status"] = "degraded"
        result["warnings"].append("controlled test: incomplete optimality proof")
        self.assertEqual(checked_result(result, {}, rows, validator=validate_plan)["status"], "degraded")

    def test_actual_http_loads_c_module_and_rechecks_sqlite_menu(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {
            "NUTRICAMPUS_DB": str(Path(directory) / "test.sqlite3"),
            "NUTRICAMPUS_OPTIMIZER_MODULE": "services.api.optimization",
            "NUTRICAMPUS_AGENT_MODULE": "", "NUTRICAMPUS_ENABLE_LIVE": "0",
        }):
            class Handler(APIHandler):
                integrations = Integrations.from_environment()

                def log_message(self, *args):
                    pass

            rows = core.menu()
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for payload, expected_status in (({"prefs": ["noEgg"], "budget_fen": 1500}, "ok"),
                                                 ({"budget_fen": 1}, "infeasible")):
                    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        connection.request("POST", "/api/plan", json.dumps(payload).encode(), {"Content-Type": "application/json"})
                        response = connection.getresponse()
                        result = json.loads(response.read())
                        self.assertEqual(response.status, 200)
                        self.assertEqual(result["status"], expected_status)
                        self.assertTrue(any(e["node"] == "solve" and ("cp_sat" in e["detail"] or "enumeration" in e["detail"])
                                            for e in result["events"]))
                        self.assertFalse(any(e["node"] == "optimizer" and e["status"] == "failed" for e in result["events"]))
                        for plan in result["plans"]:
                            self.assertTrue(validate_plan(plan["ids"], payload, rows)["pass"])
                    finally:
                        connection.close()
            finally:
                server.shutdown()
                thread.join()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
