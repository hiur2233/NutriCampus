"""PR #13 public OCR reference data: actual import, without claiming human review."""
from collections import Counter
import hashlib
import http.client
from http.server import ThreadingHTTPServer
from threading import Thread
import importlib.util
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from services.api import campus_menu, campus_nutrition, core
from services.api.optimization import solve, solve_cp_sat, validate_plan
from services.api.integrations import Integrations
from services.api.server import APIHandler
from services.api.optimization.validation import validate_dishes
from services.api.optimization.budget_policy import solve_budget


class AuthorizedCampusSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        target = Path(temp.name) / "reference.sqlite3"
        cls.db = target
        cls.csv = Path("services/api/campus_data/zjut-20261202.csv")
        cls.stats = campus_menu.import_catalog(
            cls.csv, Path("services/api/campus_data/zjut-20261202-sources.csv"), path=target)
        with patch.dict(os.environ, {"NUTRICAMPUS_CAMPUS_DB": str(target)}):
            cls.rows = campus_menu.menu()

    def test_snapshot_matches_published_import_and_keeps_unknown_facts(self):
        self.assertEqual(hashlib.sha256(self.csv.read_bytes()).hexdigest(),
                         "df9892e235b552aa9d94ec13633d9e91ecd9319da83ec93e6867126a2b1e41bc")
        self.assertEqual(self.stats["raw"], 1479)
        self.assertEqual(self.stats["imported"], 1197)
        self.assertEqual(self.stats["retained_candidates"], 282)
        self.assertEqual(Counter(row["canteen"] for row in self.rows), {"养贤府": 767, "家和堂": 430})
        snapshot = json.dumps(self.rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(snapshot).hexdigest(),
                         "ba1d7fb99deb1f294eae4d24ed3777210f61d623be1ff3d5a3488e08a2eed480")
        self.assertTrue(all(row["review_state"] == "needs_review" and row["supply_status"] == "unknown"
                            for row in self.rows))
        self.assertTrue(all(row[tag] is None for row in self.rows
                            for tag in ("egg", "meat", "mushroom", "spicy")))

    def test_all_public_fixed_order_units_pass_without_price_or_category_changes(self):
        checked = validate_dishes(self.rows)
        self.assertEqual(checked, self.rows)
        self.assertEqual(set(row["price_unit"] for row in self.rows), {"份", "套", "个", "根", "只"})
        self.assertTrue(any(row["price_basis"] == "package" and row["price_unit"] == "份" for row in self.rows))

    @unittest.skipUnless(importlib.util.find_spec("ortools"), "optional OR-Tools unavailable")
    def test_real_reference_canteens_use_cp_sat_and_unknown_exclusion_is_infeasible(self):
        for payload in ({}, {"canteen": "养贤府"}, {"canteen": "家和堂"}, {"prefs": ["noEgg"]}):
            with self.subTest(payload=payload):
                result = solve_cp_sat(payload, self.rows)
                self.assertEqual(result["status"], "infeasible" if payload.get("prefs") else "ok")
                self.assertEqual(result["diagnostics"]["backend"], "cp_sat")
                for plan in result["plans"]:
                    self.assertTrue(validate_plan(plan["ids"], payload, self.rows)["pass"])
                    self.assertEqual(plan["nutrition"]["method"], "unknown")
                    self.assertTrue(all(row["supply_status"] == "unknown" for row in plan["items"]))

    @unittest.skipUnless(importlib.util.find_spec("ortools"), "optional OR-Tools unavailable")
    def test_actual_campus_http_budget_change_keeps_economy_and_new_choices(self):
        class Handler(APIHandler):
            menu_mode = "campus"
            integrations = Integrations(solver=solve, validator=validate_plan)

            def log_message(self, *args):
                pass

        with patch.dict(os.environ, {"NUTRICAMPUS_CAMPUS_DB": str(self.db)}):
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                results = []
                previous = []
                for budget in (1500, 2000, 3000):
                    payload = {"canteen": "家和堂", "budget_fen": budget, "prefs": [], "taste": "all", "previous_ids": previous}
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        with patch("services.api.integrations.core.plan", side_effect=AssertionError("must call C")):
                            conn.request("POST", "/api/plan", json.dumps(payload), {"Content-Type": "application/json"})
                            response = conn.getresponse()
                            result = json.loads(response.read())
                        self.assertEqual(response.status, 200)
                        self.assertEqual(result["status"], "ok")
                        self.assertTrue(any("cp_sat" in event["detail"] for event in result["events"]))
                        self.assertEqual(len(result["plans"]), 3)
                        for plan in result["plans"]:
                            self.assertTrue(validate_plan(plan["ids"], payload, self.rows)["pass"])
                            self.assertTrue(all(d["available"] is None for d in plan["items"]))
                            expected_nutrition = campus_nutrition.for_plan(plan["items"]) or core._nutrition(plan["items"])
                            self.assertEqual(plan["nutrition"], expected_nutrition)
                            if plan["nutrition"]["method"] == campus_nutrition.METHOD:
                                self.assertIn("参考份量", "".join(result["warnings"]))
                        previous = result["plans"][0]["ids"]
                        results.append(result)
                    finally:
                        conn.close()
                self.assertEqual([[p["price_fen"] for p in r["plans"]] for r in results],
                                 [[1500,1500,400],[2000,2000,400],[3000,3000,400]])
            finally:
                server.shutdown()
                thread.join()
                server.server_close()

    @unittest.skipUnless(importlib.util.find_spec("ortools"), "optional OR-Tools unavailable")
    def test_five_real_reference_regenerations_with_explicit_rice_lock(self):
        rice = next(d["id"] for d in self.rows if d["canteen"] == "家和堂"
                    and d["category"] == "主食" and d["price_fen"] <= 300)
        payload = {"canteen": "家和堂", "budget_fen": 3000, "prefs": [], "taste": "all"}
        history, tops = [], []
        for _ in range(5):
            result = solve(payload, self.rows, recommendation_context={
                "recent_plan_ids": history[-20:], "required_ids": [rice]})
            self.assertEqual(result["status"], "ok")
            prices = [p["price_fen"] for p in result["plans"]]
            self.assertEqual(prices, sorted(prices, reverse=True))
            self.assertEqual(len(prices), 3)
            for plan in result["plans"]:
                self.assertTrue(validate_plan(plan["ids"], payload, self.rows, required_ids=[rice])["pass"])
            tops.append(tuple(sorted((d["category"], "".join(d["name"].split()))
                                     for d in result["plans"][0]["items"])))
            history.extend(p["ids"] for p in result["plans"])
        self.assertEqual(len(set(tops)), 5)

    def test_keep_exact_nanchang_noodle_id_exclude_fried_egg_under_30(self):
        noodles = [d for d in self.rows if d["canteen"] == "家和堂" and d["name"] == "南昌拌粉"]
        eggs = [d for d in self.rows if d["canteen"] == "家和堂" and d["name"] == "煎蛋"]
        self.assertEqual({d["id"] for d in noodles}, {"FOOD-20261202-0012", "FOOD-20261202-0367"})
        self.assertEqual([d["id"] for d in eggs], ["FOOD-20261202-0001"])
        veg = min((d for d in self.rows if d["canteen"] == "家和堂" and d["category"] == "蔬菜"),
                  key=lambda d: (d["price_fen"], d["id"]))
        engines = [("enumeration", lambda p, ds, **kw: solve_budget(p, ds, backend="enumeration", **kw))]
        if importlib.util.find_spec("ortools"):
            engines.append(("production_cp_sat", solve))
        for noodle in noodles:
            previous = [noodle["id"], eggs[0]["id"], veg["id"]]
            base = {"canteen": "家和堂", "budget_fen": 3000, "prefs": [], "taste": "all"}
            self.assertTrue(core.validate_plan(previous, base, self.rows)["pass"])
            payload = dict(base, previous_ids=previous, excluded_ids=[d["id"] for d in eggs])
            for name, engine in engines:
                with self.subTest(noodle_id=noodle["id"], engine=name):
                    result = engine(payload, self.rows, recommendation_context={"required_ids": [noodle["id"]]})
                    self.assertEqual(result["status"], "ok")
                    self.assertEqual(len(result["plans"]), 3)
                    for plan in result["plans"]:
                        self.assertIn(noodle["id"], plan["ids"])
                        self.assertFalse(set(payload["excluded_ids"]) & set(plan["ids"]))
                        self.assertTrue(any(d["category"] == "配菜" and d["id"] not in payload["excluded_ids"]
                                            for d in plan["items"]))
                        self.assertTrue(validate_plan(plan["ids"], payload, self.rows,
                                                      required_ids=[noodle["id"]])["pass"])
                        self.assertTrue(core.validate_plan(plan["ids"], payload, self.rows)["pass"])
                        self.assertEqual(plan["price_fen"], sum(d["price_fen"] for d in plan["items"]))
                        self.assertLessEqual(plan["price_fen"], 3000)


if __name__ == "__main__":
    unittest.main()
