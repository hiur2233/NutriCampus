"""TASK-010 campus-scale regression using synthetic, explicitly non-collected menus.

The 1,479-row fixture matches the reported raw catalog size; it is not the E
catalog and does not certify real supply, prices, ingredients or public consent.
"""
from collections import Counter
from contextlib import closing
from copy import deepcopy
import http.client
from http.server import ThreadingHTTPServer
import importlib.util
import itertools
import json
import os
from pathlib import Path
import random
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from services.api import core
from services.api.integrations import Integrations
from services.api.optimization import solver
from services.api.optimization.validation import conditions, validate_dishes, validate_plan
from services.api.server import APIHandler


HAS_CP = importlib.util.find_spec("ortools") is not None


def offering(identifier, category="套餐", **updates):
    row = {"id": identifier, "name": "同名合成测试菜", "canteen": "合成食堂甲",
           "window": "合成测试窗口", "category": category, "price_fen": 300,
           "available": True, "spicy": False, "meat": False, "egg": False,
           "mushroom": False, "origin": "demo", "source": "synthetic-campus-scale-test-only"}
    row.update(updates)
    return row


def large_menu(size=1479):
    categories = ("主食", "配菜", "蔬菜", "套餐")
    return [offering(f"synthetic-{i:04d}", categories[i % 4],
                     name=("米饭", "豆腐", "青菜", "牛肉盖饭")[i % 4],
                     canteen="合成食堂甲" if i < size // 2 else "合成食堂乙",
                     price_fen=200 + (i * 53) % 900,
                     spicy=i % 7 == 0,
                     egg=None if i % 11 == 0 else False,
                     mushroom=None if i % 13 == 0 else False,
                     available=i % 17 != 0) for i in range(size)]


def all_feasible(payload, rows):
    """Independent full-subset oracle; does not use optimizer preparation/ranking."""
    plates = []
    for size in (1, 3):
        for plate in itertools.combinations(rows, size):
            ids = frozenset(d["id"] for d in plate)
            if core.validate_plan(list(ids), payload, rows)["pass"]:
                plates.append((ids, plate))
    return plates


def oracle_primary(plate, payload):
    return (-len(set(payload.get("previous_ids", [])) & {d["id"] for d in plate}),
            -core._preference(plate, payload.get("goal", "balanced")),
            sum(d["price_fen"] for d in plate))


class PruningCorrectnessTests(unittest.TestCase):
    def engines(self):
        yield solver.solve_enumeration
        if HAS_CP:
            yield solver.solve_cp_sat

    def assert_sequential_oracle(self, result, payload, rows):
        remaining = all_feasible(payload, rows)
        self.assertEqual(result["status"], "ok" if remaining else "infeasible")
        self.assertEqual(len(result["plans"]), min(3, len(remaining)))
        overlap = Counter()
        seen = set()
        first_price = result["plans"][0]["price_fen"] if result["plans"] else 0
        for index, plan in enumerate(result["plans"]):
            chosen = frozenset(plan["ids"])
            self.assertNotIn(chosen, seen)
            self.assertTrue(validate_plan(plan["ids"], payload, rows)["pass"])
            self.assertEqual(plan["price_fen"], sum(d["price_fen"] for d in plan["items"]))
            def rank(pair):
                keep, goal, price = oracle_primary(pair[1], payload)
                if index == 0:
                    return keep, goal, price
                keys = [(d["canteen"], d["category"], "".join(d["name"].split()).casefold()) for d in pair[1]]
                target = 3*first_price + index*(payload.get("budget_fen", 2000)-first_price)
                return keep, goal, sum(overlap[k] for k in keys), abs(3*price-target), price
            best = min(rank(pair) for pair in remaining)
            actual = rank((chosen, plan["items"]))
            self.assertEqual(actual, best, (payload, plan, best))
            seen.add(chosen)
            remaining = [pair for pair in remaining if pair[0] != chosen]
            overlap.update((d["canteen"], d["category"], "".join(d["name"].split()).casefold()) for d in plan["items"])

    def test_three_leaders_preserve_all_three_sequential_portfolio_objectives(self):
        # >3 equal-signature items per slot, cheap/expensive ties and previous
        # membership all interact with no-good exclusions and overlap penalties.
        rows = [offering(f"{slot}-{i}", category,
                         name=("杂粮饭", "豆腐", "青菜")[slot],
                         price_fen=200 + i // 3 * 50, spicy=i % 2 == 0)
                for slot, category in enumerate(core.CATEGORIES) for i in range(6)]
        rows += [offering(f"combo-{i}", price_fen=700+i//2*10) for i in range(6)]
        for payload in ({}, {"goal": "activity"}, {"goal": "strength", "taste": "spicy"},
                        {"previous_ids": ["0-5", "1-5", "2-5"], "budget_fen": 1000},
                        {"previous_ids": [f"0-{i}" for i in range(6)], "excluded_ids": ["1-0"]}):
            for engine in self.engines():
                with self.subTest(engine=engine.__name__, payload=payload):
                    result = engine(payload, rows)
                    self.assert_sequential_oracle(result, payload, rows)

    def test_random_small_full_search_matches_pruned_and_unpruned_for_each_plan(self):
        randomizer = random.Random(20261202)
        for case in range(16):
            rows = [offering(str(i), (*core.CATEGORIES, "套餐")[i % 4],
                             name=("杂粮饭", "豆腐", "青菜", "套餐")[i % 4] + str(i//4),
                             price_fen=randomizer.choice([100, 200, 300, 500]),
                             spicy=randomizer.choice([True, False, None]),
                             egg=randomizer.choice([False, False, None]),
                             canteen=randomizer.choice(["合成食堂甲", "合成食堂乙"]))
                    for i in range(12)]
            payload = {"goal": randomizer.choice(["balanced", "strength", "activity"]),
                       "budget_fen": randomizer.choice([300, 600, 1000]),
                       "taste": randomizer.choice(["all", "mild", "spicy"]),
                       "prefs": randomizer.choice([[], ["noEgg"]]),
                       "previous_ids": ["9", "10"], "excluded_ids": ["2"]}
            for engine in self.engines():
                for prune in (False, True):
                    with self.subTest(case=case, engine=engine.__name__, prune=prune):
                        self.assert_sequential_oracle(engine(payload, rows, prune=prune), payload, rows)

    def test_late_goal_and_previous_items_survive_hundreds_of_cheap_decoys(self):
        rows = [offering(f"early-{i:04d}", "配菜", name="土豆", price_fen=100) for i in range(600)]
        rows += [offering("rice", "主食", name="米饭", price_fen=200),
                 offering("veg", "蔬菜", name="青菜", price_fen=200),
                 offering("zz-late-protein", "配菜", name="豆腐", price_fen=600),
                 offering("zz-late-previous", "配菜", name="土豆", price_fen=700)]
        for engine in self.engines():
            with self.subTest(engine=engine.__name__):
                self.assertIn("zz-late-protein", engine({"goal": "strength"}, rows)["plans"][0]["ids"])
                payload = {"goal": "strength", "previous_ids": ["rice", "veg", "zz-late-previous"]}
                self.assertIn("zz-late-previous", engine(payload, rows)["plans"][0]["ids"])

    def test_late_confirmed_spicy_item_cannot_be_lost_by_global_top_k(self):
        rows = [offering(f"early-{i:04d}", price_fen=100) for i in range(600)]
        rows += [offering("zz-only-spicy", spicy=True, price_fen=900)]
        for engine in self.engines():
            result = engine({"taste": "spicy"}, rows)
            self.assertEqual(result["status"], "ok")
            self.assertEqual([p["ids"] for p in result["plans"]], [["zz-only-spicy"]])

    def test_budget_lower_bounds_remove_impossible_slots_but_keep_combo(self):
        rows = [offering("rice", "主食", price_fen=400),
                offering("side", "配菜", price_fen=400),
                offering("veg", "蔬菜", price_fen=400), offering("combo", price_fen=700)]
        for engine in self.engines():
            result = engine({"budget_fen": 1000}, rows)
            self.assertEqual([p["ids"] for p in result["plans"]], [["combo"]])
            self.assertEqual(result["diagnostics"]["feasible_slot_count"], 1)
            self.assertEqual(engine({"budget_fen": 1000}, rows[:-1])["status"], "infeasible")

    def test_slot_bound_is_per_canteen_and_never_combines_two_canteens(self):
        rows = [offering("a-rice", "主食", price_fen=100),
                offering("a-side", "配菜", price_fen=900),
                offering("a-veg", "蔬菜", price_fen=100),
                offering("b-rice", "主食", price_fen=900, canteen="合成食堂乙"),
                offering("b-side", "配菜", price_fen=100, canteen="合成食堂乙"),
                offering("b-veg", "蔬菜", price_fen=100, canteen="合成食堂乙")]
        for engine in self.engines():
            result = engine({"budget_fen": 600}, rows)
            self.assertEqual(result["status"], "infeasible")
            self.assertTrue(result["diagnostics"]["infeasibility_proven"])

    def test_explicit_categories_for_noodles_and_rice_bowls_are_authoritative(self):
        rows = [offering("noodles", "套餐", name="牛肉面", price_fen=1000),
                offering("rice-bowl", "套餐", name="鸡肉盖饭", price_fen=900),
                offering("single-noodles", "主食", name="面条", price_fen=300)]
        for engine in self.engines():
            result = engine({}, rows)
            self.assertEqual({tuple(p["ids"]) for p in result["plans"]}, {("noodles",), ("rice-bowl",)})
            self.assertNotIn("single-noodles", {i for p in result["plans"] for i in p["ids"]})

    def test_duplicate_names_keep_distinct_prices_and_sources_but_duplicate_ids_fail(self):
        rows = [offering("same-name-1", price_fen=500, source="synthetic-source-1"),
                offering("same-name-2", price_fen=600, source="synthetic-source-2"),
                offering("same-name-3", price_fen=700, source="synthetic-source-3")]
        for engine in self.engines():
            result = engine({}, rows)
            self.assertEqual({p["ids"][0] for p in result["plans"]}, {d["id"] for d in rows})
            original = {d["id"]: d["source"] for d in rows}
            self.assertTrue(all(p["items"][0]["source"] == original[p["ids"][0]] for p in result["plans"]))
            with self.assertRaises(ValueError):
                engine({}, rows + [deepcopy(rows[0])])

    def test_repeated_swaps_retain_other_slots_while_exclusions_accumulate(self):
        rows = [offering("rice", "主食", name="杂粮饭", price_fen=200),
                offering("veg", "蔬菜", name="青菜", price_fen=200)]
        rows += [offering(f"side-{i}", "配菜", name="豆腐", price_fen=400+i*10) for i in range(6)]
        for engine in self.engines():
            payload = {"goal": "strength", "prefs": ["noEgg"], "budget_fen": 1000,
                       "previous_ids": ["rice", "veg", "side-0"], "excluded_ids": []}
            for turn in range(4):
                payload["excluded_ids"].append(f"side-{turn}")
                result = engine(payload, rows)
                ids = result["plans"][0]["ids"]
                self.assertEqual(set(ids), {"rice", "veg", f"side-{turn+1}"})
                self.assertFalse(set(ids) & set(payload["excluded_ids"]))
                payload["previous_ids"] = ids
            result = engine(dict(payload, budget_fen=1), rows)
            self.assertEqual(result["status"], "infeasible")

    def test_unknown_ingredients_and_supply_are_not_satisfied_by_reference_metadata(self):
        rows = [offering("reference", origin="collected", reference_eligible=True,
                         supply_status="unknown", egg=None, meat=None, mushroom=None)]
        for engine in self.engines():
            for pref in ("noEgg", "noMeat", "noMushroom"):
                result = engine({"prefs": [pref]}, rows)
                self.assertEqual(result["status"], "infeasible")
                self.assertEqual(result["diagnostics"]["unknown_ingredient_rejections"], 1)
                self.assertTrue(any("未知" in warning for warning in result["warnings"]))
            # available=True is A's explicit internal eligibility projection. C
            # never creates this projection from public available=None itself.
            with self.assertRaises(ValueError):
                engine({}, [dict(rows[0], available=None)])
            self.assertEqual(engine({}, [dict(rows[0], available=False)])["status"], "infeasible")

    def test_weight_prices_are_not_silently_interpreted_as_servings(self):
        for engine in self.engines():
            for metadata in ({"price_basis": "weight"}, {"price_basis": "unknown"}, {"price_unit": "斤"}):
                with self.subTest(engine=engine.__name__, metadata=metadata), self.assertRaises(ValueError):
                    engine({}, [offering("weight", **metadata)])


@unittest.skipUnless(HAS_CP, "optional OR-Tools not installed")
class CampusScaleCPTests(unittest.TestCase):
    def test_1479_rows_really_use_cp_sat_and_report_all_stages(self):
        rows = large_menu()
        before = deepcopy(rows)
        result = solver.solve_cp_sat({"goal": "strength", "budget_fen": 2000}, rows, time_limit_s=2)
        self.assertIn(result["status"], ("ok", "degraded"))
        self.assertTrue(result["plans"], "bounded search must retain a checked incumbent")
        facts = result["diagnostics"]
        self.assertEqual(facts["backend"], "cp_sat")
        self.assertEqual(facts["raw_menu_count"], 1479)
        self.assertGreaterEqual(facts["pruned_count"], 0)
        self.assertLessEqual(facts["model_candidate_count"], facts["raw_menu_count"])
        self.assertTrue(facts["primary_optimal"])
        self.assertEqual(len(facts["plan_optimal"]), len(result["plans"]))
        self.assertTrue(facts["solver_statuses"])
        self.assertLess(facts["duration_ms"], 5000)
        if result["status"] == "ok":
            self.assertTrue(all(facts["plan_optimal"]))
        else:
            self.assertFalse(facts["infeasibility_proven"])
            self.assertTrue(any("时限" in w for w in result["warnings"]))
        self.assertEqual(set(facts["timing_ms"]), {"import", "validation", "filter", "build", "search", "verification", "total"})
        self.assertTrue(all(value >= 0 for value in facts["timing_ms"].values()))
        for plan in result["plans"]:
            self.assertTrue(core.validate_plan(plan["ids"], {"goal": "strength", "budget_fen": 2000}, rows)["pass"])
            self.assertTrue(validate_plan(plan["ids"], {"goal": "strength", "budget_fen": 2000}, rows)["pass"])
        self.assertEqual(rows, before)

    def test_primary_proof_survives_timeout_before_later_alternatives(self):
        cp = solver._cp_module()
        real_engine = cp.CpSolver()
        unknown_engine = SimpleNamespace(parameters=SimpleNamespace(), solve=lambda model: cp.UNKNOWN,
                                         status_name=lambda value: "UNKNOWN")
        rows = [offering(str(i)) for i in range(4)]
        with patch.object(cp, "CpSolver", side_effect=[real_engine, unknown_engine]):
            result = solver.solve_cp_sat({}, rows)
        self.assertEqual(result["status"], "degraded")
        self.assertEqual(len(result["plans"]), 1)
        self.assertTrue(result["diagnostics"]["primary_optimal"])
        self.assertEqual(result["diagnostics"]["plan_optimal"], [True])
        self.assertFalse(result["diagnostics"]["infeasibility_proven"])
        self.assertEqual(result["diagnostics"]["solver_statuses"], ["OPTIMAL", "UNKNOWN"])
        self.assertTrue(validate_plan(result["plans"][0]["ids"], {}, rows)["pass"])

    def test_unproven_later_incumbent_does_not_erase_primary_proof(self):
        cp = solver._cp_module()
        first, second = cp.CpSolver(), cp.CpSolver()
        actual_solve = second.solve

        def feasible(model):
            self.assertEqual(actual_solve(model), cp.OPTIMAL)
            return cp.FEASIBLE

        with patch.object(second, "solve", side_effect=feasible), patch.object(cp, "CpSolver", side_effect=[first, second]):
            result = solver.solve_cp_sat({}, [offering(str(i)) for i in range(4)])
        self.assertEqual(result["status"], "degraded")
        self.assertTrue(result["diagnostics"]["primary_optimal"])
        self.assertEqual(result["diagnostics"]["plan_optimal"], [True, False])
        self.assertEqual(len(result["plans"]), 2)

    def test_simulated_cold_import_is_visible_but_excluded_from_search_budget(self):
        # Deterministic time-offset test double, not a measured import benchmark.
        # Advance both clocks by 5s in _cp_module with a 0.5s active request limit.
        cp = solver._cp_module()
        original_monotonic, original_perf = solver.time.monotonic, solver.time.perf_counter
        clock_offset = [0.0]

        def delayed_import():
            clock_offset[0] += 5.0
            return cp

        with patch.object(solver, "_cp_module", side_effect=delayed_import), \
             patch.object(solver.time, "monotonic", side_effect=lambda: original_monotonic()+clock_offset[0]), \
             patch.object(solver.time, "perf_counter", side_effect=lambda: original_perf()+clock_offset[0]):
            result = solver.solve_cp_sat({}, [offering("only")], time_limit_s=0.5)
        self.assertEqual(result["status"], "ok")
        self.assertGreaterEqual(result["diagnostics"]["timing_ms"]["import"], 5000)
        self.assertGreater(result["diagnostics"]["duration_ms"], 5000)
        self.assertLess(result["diagnostics"]["active_duration_ms"], result["diagnostics"]["duration_ms"])

    def test_existing_a_adapter_runs_1479_without_silent_core_fallback(self):
        integration = Integrations(solver=solver.solve, validator=validate_plan)
        payload = {"goal": "strength", "prefs": ["noEgg"], "budget_fen": 1800}
        rows = large_menu()
        with patch("services.api.integrations.core.plan", side_effect=AssertionError("must execute C, not fallback")):
            result = integration.plan(payload, rows)
        self.assertIn(result["status"], ("ok", "degraded"))
        self.assertTrue(result["plans"])
        self.assertTrue(any(e["node"] == "solve" and "cp_sat" in e["detail"] for e in result["events"]))
        self.assertFalse(any(e["node"] == "optimizer" for e in result["events"]))
        self.assertTrue(all(validate_plan(plan["ids"], payload, rows)["pass"] for plan in result["plans"]))

    def test_actual_http_reads_1479_isolated_sqlite_rows_and_calls_c(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {
            "NUTRICAMPUS_DB": str(Path(directory) / "synthetic.sqlite3"),
            "NUTRICAMPUS_OPTIMIZER_MODULE": "services.api.optimization",
            "NUTRICAMPUS_AGENT_MODULE": "", "NUTRICAMPUS_ENABLE_LIVE": "0",
        }):
            # The public CSV importer remains A-owned and capped independently.
            # Insert only test facts into a new disposable DB, never the real DB.
            rows = large_menu()
            with closing(sqlite3.connect(os.environ["NUTRICAMPUS_DB"])) as db, db:
                db.execute(core.SCHEMA)
                db.executemany(core.INSERT, rows)

            class Handler(APIHandler):
                integrations = Integrations.from_environment()

                def log_message(self, *args):
                    pass

            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                payload = {"canteen": "合成食堂乙", "prefs": ["noEgg"], "taste": "mild", "budget_fen": 1800}
                for path, body in (("/api/menu", None), ("/api/plan", json.dumps(payload).encode())):
                    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        with patch("services.api.integrations.core.plan", side_effect=AssertionError("C fallback forbidden in test")):
                            connection.request("GET" if body is None else "POST", path, body, {"Content-Type": "application/json"})
                            response = connection.getresponse()
                            result = json.loads(response.read())
                        self.assertEqual(response.status, 200)
                        if body is None:
                            self.assertEqual(len(result["dishes"]), 1479)
                        else:
                            self.assertIn(result["status"], ("ok", "degraded"))
                            self.assertTrue(result["plans"])
                            self.assertTrue(any(e["node"] == "solve" and "cp_sat" in e["detail"] for e in result["events"]))
                            self.assertTrue(all(validate_plan(plan["ids"], payload, rows)["pass"] for plan in result["plans"]))
                    finally:
                        connection.close()
            finally:
                server.shutdown()
                thread.join()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
