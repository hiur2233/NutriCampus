"""Campus-mode regressions with synthetic menu rows and real SQLite/HTTP."""
from contextlib import closing
import csv
import http.client
from http.server import ThreadingHTTPServer
from importlib.util import find_spec
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from services.api import campus_menu, campus_nutrition, core
from services.api.integrations import Integrations
from services.api.optimization import solve, validate_plan
from services.api.server import APIHandler


class CampusReferenceTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.folder = Path(folder)
        self.catalog = self.folder / "campus.sqlite3"
        self.legacy = self.folder / "legacy.sqlite3"
        self.enterContext(patch.dict(os.environ, {
            "NUTRICAMPUS_CAMPUS_DB": str(self.catalog),
            "NUTRICAMPUS_DB": str(self.legacy),
        }))
        self.menu_csv = self.folder / "test-menu.csv"
        self.sources_csv = self.folder / "test-sources.csv"
        self.sources_csv.write_text("source_id\nSRC-FIXTURE-1\nSRC-FIXTURE-2\n", encoding="utf-8")
        self.locations = {"canteens": {"east": "养贤府"}, "school_ids": ["school-fixture"]}
        self.base = [
            self.item("staple", "staple", "200"),
            self.item("protein", "protein_side", "400", notes="价目原文=4元；计价单位=个"),
            self.item("veg", "vegetable", "300"),
            self.item("combo", "combo", "1000", canteen_id="家和堂", price_basis="package"),
        ]

    def item(self, identifier, category, price, **updates):
        row = dict.fromkeys(campus_menu.MENU_FIELDS, "")
        row.update(offering_id=identifier, name_normalized=f"测试_{identifier}",
                   school_id="school-fixture", canteen_id="east", window_id="测试档口",
                   category=category, price_fen=price, price_basis="serving",
                   meal_slot="lunch", availability="unknown", record_origin="collected",
                   review_state="needs_review", source_ids="SRC-FIXTURE-1",
                   egg="false")
        return dict(row, **updates)

    def write_rows(self, rows):
        with self.menu_csv.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=sorted(campus_menu.MENU_FIELDS | {"notes"}))
            writer.writeheader()
            writer.writerows(rows)

    def import_rows(self, rows):
        self.write_rows(rows)
        return campus_menu.import_catalog(self.menu_csv, self.sources_csv, self.locations)

    def test_reference_eligibility_and_rollback(self):
        use = self.base[0]
        reviewed = dict(use, offering_id="reviewed-staple", review_state="verified",
                        reviewer_id="reviewer-fixture", verified_at="2026-12-02T12:00:00+08:00",
                        source_ids="SRC-FIXTURE-2", meal_slot="dinner")
        stats = self.import_rows([
            *self.base, reviewed,
            self.item("weight", "protein_side", "400", price_basis="weight"),
            self.item("no-source", "staple", "100", source_ids="UNKNOWN"),
            self.item("no-category", "unknown", "400"),
            self.item("no-price", "staple", ""),
            self.item("add-noodles", "staple", "100", name_normalized="加面"),
            self.item("fake-review", "staple", "100", review_state="verified"),
        ])
        self.assertEqual((stats["raw"], stats["imported"], stats["retained_candidates"]), (11, 4, 7))
        self.assertEqual(stats["by_canteen"], {
            "养贤府": {"主食": 1, "配菜": 1, "蔬菜": 1},
            "家和堂": {"套餐": 1},
        })
        self.assertEqual(stats["candidate_reasons"]["加量项，独立供应未确认"], 1)
        dishes = {item["id"]: item for item in campus_menu.menu()}
        self.assertIsNone(dishes["protein"]["egg"])
        self.assertEqual(dishes["protein"]["price_unit"], "个")
        self.assertEqual(dishes["combo"]["price_unit"], "套")
        self.assertIs(dishes["reviewed-staple"]["egg"], False)
        self.assertEqual(dishes["reviewed-staple"]["review_state"], "verified")
        self.assertEqual(dishes["reviewed-staple"]["source_ids"], ["SRC-FIXTURE-1", "SRC-FIXTURE-2"])
        self.assertEqual(dishes["reviewed-staple"]["meal_slots"], ["dinner", "lunch"])
        with closing(sqlite3.connect(self.catalog)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM campus_candidates").fetchone(), (7,))
        with self.assertRaises(ValueError):
            self.import_rows([self.item("bad", "staple", "")])
        self.assertEqual(len(campus_menu.menu()), 4)
        self.assertEqual(len(core.menu()), 27)

    def http(self, mode):
        class Handler(APIHandler):
            menu_mode = mode
            integrations = Integrations(solver=solve, validator=validate_plan)
            web_dir = core.ROOT / "apps/web"

        server = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), Handler))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.shutdown)

        def call(route, payload=None):
            conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=15)
            try:
                data = None if payload is None else json.dumps(payload).encode("utf-8")
                conn.request("GET" if data is None else "POST", route, data,
                             {"Content-Type": "application/json"})
                response = conn.getresponse()
                body = response.read()
                if response.getheader("Content-Type").startswith("application/json"):
                    body = json.loads(body)
                return response.status, body
            finally:
                conn.close()
        return call

    def test_missing_campus_never_uses_demo(self):
        call = self.http("campus")
        status, result = call("/api/menu")
        self.assertEqual((status, result["error"]["code"]), (503, "MENU_UNAVAILABLE"))
        self.assertFalse(self.catalog.exists())
        self.assertFalse(self.legacy.exists())

    def test_http_campus_and_demo_switch(self):
        self.import_rows(self.base)
        call = self.http("campus")
        self.assertEqual(call("/")[0], 200)
        self.assertEqual(call("/api/status")[1]["menu_mode"], "campus")
        status, menu = call("/api/menu")
        self.assertEqual((status, menu["menu_mode"], menu["school"]), (200, "campus", "浙江工业大学"))
        self.assertIn("以食堂实际为准", menu["notice"])
        self.assertEqual({item["canteen"] for item in menu["dishes"]}, {"养贤府", "家和堂"})
        self.assertTrue(all(item["available"] is None and item["reference_eligible"]
                            and item["origin"] == "collected" for item in menu["dishes"]))
        expected_engine = "cp_sat:" if find_spec("ortools") else "enumeration:"
        for budget in (1000, 1500, 2000, 3000):
            for canteen in campus_menu.CANTEENS:
                with self.subTest(budget=budget, canteen=canteen):
                    status, result = call("/api/plan", {"budget_fen": budget, "canteen": canteen})
                    self.assertEqual((status, result["status"], result["mode"]), (200, "ok", "rule"))
                    self.assertEqual(result["warnings"][0], campus_menu.NOTICE)
                    self.assertTrue(any(expected_engine in e["detail"] for e in result["events"]))
                    plan = result["plans"][0]
                    self.assertLessEqual(plan["price_fen"], budget)
                    self.assertEqual({item["canteen"] for item in plan["items"]}, {canteen})
                    self.assertEqual(plan["nutrition"]["method"], "unknown")
                    self.assertTrue(all(item["available"] is None for item in plan["items"]))
                    categories = ["主食", "配菜", "蔬菜"] if canteen == "养贤府" else ["套餐"]
                    self.assertCountEqual([item["category"] for item in plan["items"]], categories)
        for payload in ({"budget_fen": 1}, {"prefs": ["noEgg"]}, {"taste": "mild"}):
            status, result = call("/api/plan", payload)
            self.assertEqual((status, result["status"], result["plans"]), (200, "infeasible", []))
        demo = self.http("demo")
        self.assertEqual(demo("/api/status")[1]["menu_mode"], "demo")
        dishes = demo("/api/menu")[1]["dishes"]
        self.assertEqual(len(dishes), 27)
        self.assertTrue(all(item["origin"] == "demo" for item in dishes))
        self.assertFalse(self.legacy.exists())

    def test_large_pool_routes_without_truncating(self):
        rows = [self.item(f"extra-{i}", "combo", "2000", price_basis="package")
                for i in range(501)]
        self.import_rows([*self.base, *rows])
        call = self.http("campus")
        self.assertEqual(len(call("/api/menu")[1]["dishes"]), 505)
        _, filtered = call("/api/plan", {"budget_fen": 1000})
        self.assertEqual(filtered["status"], "ok")
        self.assertFalse(any(event["node"] == "optimizer" for event in filtered["events"]))
        engine = "cp_sat:" if find_spec("ortools") else "enumeration:"
        for canteen in ("", "养贤府"):
            _, large = call("/api/plan", {"budget_fen": 2000, "canteen": canteen,
                                          "previous_ids": ["extra-500"]})
            self.assertEqual(large["status"], "ok")
            self.assertTrue(any(engine in event["detail"] for event in large["events"]))
            self.assertFalse(any(event["node"] == "optimizer" for event in large["events"]))
            self.assertIn("extra-500", large["plans"][0]["ids"])
            self.assertTrue(all(plan["price_fen"] <= 2000 for plan in large["plans"]))

    def test_bundled_estimates_reach_campus_api_without_changing_food_tags(self):
        source = core.ROOT / "services/api/campus_data"
        campus_menu.import_catalog(source / "zjut-20261202.csv", source / "zjut-20261202-sources.csv")
        call = self.http("campus")
        status, menu = call("/api/menu")
        self.assertEqual(status, 200)
        self.assertEqual(len(menu["dishes"]), 1197)
        self.assertEqual(sum("nutrition" in item for item in menu["dishes"]), 1196)
        tofu = next(item for item in menu["dishes"] if item["id"] == "FOOD-20261202-1246")
        self.assertEqual(tofu["name"], "青菜豆腐")
        self.assertIn("养贤自选菜", tofu["window"])
        self.assertEqual(tofu["nutrition"]["reference_serving_g"], 150)
        self.assertEqual(tofu["ingredient_reference"]["meat"], "likely_absent")
        self.assertEqual(tofu["ingredient_reference"]["egg"], "likely_absent")
        self.assertIsNone(tofu["meat"])
        self.assertIsNone(tofu["egg"])

        request = {"budget_fen": 1500, "canteen": "养贤府"}
        status, response = call("/api/plan", request)
        self.assertEqual((status, response["status"]), (200, "ok"))
        plan = response["plans"][0]
        self.assertEqual(plan["nutrition"]["method"], "reference_template_estimate")
        for key in core.NUTRIENTS:
            totals = [sum(item["nutrition"][key][bound] for item in plan["items"]) for bound in (0, 1)]
            self.assertEqual(plan["nutrition"][key], totals)
        self.assertIn("营养区间按参考份量估算，资料不足项显示未知。", response["warnings"])
        self.assertNotIn("无经核验的每份配方营养数据，营养保持未知。", response["warnings"])
        _, excluded = call("/api/plan", dict(request, prefs=["noEgg"]))
        self.assertEqual(excluded["status"], "infeasible")
        self.assertEqual(excluded["no_solution_reason"], "ingredient_information")
        for pref, tag in (("noMeat", "meat"), ("noEgg", "egg"), ("noMushroom", "mushroom")):
            with self.subTest(pref=pref):
                status, based_on_names = call("/api/plan", dict(
                    budget_fen=3000, canteen="家和堂", prefs=[pref], preference_basis="reference"))
                self.assertEqual((status, based_on_names["status"]), (200, "ok"))
                self.assertEqual(based_on_names["preference_basis"], "reference")
                for option in based_on_names["plans"]:
                    self.assertLessEqual(option["price_fen"], 3000)
                    self.assertTrue(all(item[tag] is None and item["ingredient_reference"][tag] == "likely_absent"
                                        for item in option["items"]))
        self.assertEqual(call("/api/chat", {**request, "text": "不吃蛋", "preference_basis": "reference"})[0], 400)

        altered = campus_nutrition.attach(dict(tofu, price_fen=985, nutrition=None))
        self.assertIsNone(altered["nutrition"])
        self.assertIsNone(campus_nutrition.for_plan([tofu, altered]))
