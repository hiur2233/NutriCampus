"""Spice evidence intake and identical mild constraints across planning paths."""
from collections import Counter
import csv
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from agents import workflow
from services.api import campus_menu, core, model_context, spice
from services.api.integrations import Integrations
from services.api.optimization import solve, solve_cp_sat, solve_enumeration, validate_plan, warmup
from services.api.server import APIHandler
from tests.agents.test_campus_dialogue import ModelDouble


class MildPlanningTests(unittest.TestCase):
    def offering(self, identifier):
        return {"id": identifier, "name": "同名菜", "canteen": "家和堂", "window": "测试档口",
                "category": "套餐", "price_fen": 500, "available": True, "spicy": None,
                "origin": "collected", "source": "离线测试", "meat": None, "egg": None, "mushroom": None}

    def test_duplicate_conflicts_and_identity(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "labels.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(spice.FIELDS)
                writer.writerows([
                    ("a", "同名菜", "家和堂", "辣", "已确认", "价目牌"),
                    ("a", "同名菜", "家和堂", "不辣", "参考", "做法推断"),
                    ("b", "同名菜", "家和堂", "不辣", "参考", "做法推断"),
                    ("b", "同名菜", "家和堂", "不辣", "参考", "做法推断"),
                    ("c", "同名菜", "家和堂", "辣", "已确认", "价目牌一"),
                    ("c", "同名菜", "家和堂", "不辣", "已确认", "价目牌二"),
                    ("d", "同名菜", "养贤府", "不辣", "参考", "食堂不符"),
                    ("e", "其他菜", "家和堂", "不辣", "参考", "菜名不符"),
                    ("f", "同名菜", "家和堂", "辣", "参考", "常见做法"),
                ])
            labels = spice.load_labels(path)
        dishes = {key: spice.attach(self.offering(key), labels) for key in "abcdefg"}
        self.assertIs(dishes["a"]["spicy"], True)
        self.assertEqual(dishes["a"]["spice_evidence"]["basis"], ["价目牌"])
        self.assertIsNone(dishes["b"]["spicy"])
        self.assertEqual(dishes["b"]["spice_evidence"]["basis"], ["做法推断"])
        self.assertEqual(dishes["c"]["spice_evidence"]["level"], "unknown")
        self.assertEqual(dishes["c"]["spice_evidence"]["basis"][1:], ["价目牌一", "价目牌二"])
        self.assertEqual([key for key, dish in dishes.items() if spice.allows_mild(dish)], ["b"])
        conflict = spice.attach({**self.offering("a"), "spicy": False}, labels)
        self.assertIsNone(conflict["spicy"])
        self.assertFalse(spice.allows_mild(conflict))
        known = spice.attach({**self.offering("f"), "spicy": False}, labels)
        self.assertIs(known["spicy"], False)
        self.assertTrue(spice.allows_mild(known))

        payload = {"taste": "mild", "budget_fen": 2000, "canteen": "家和堂"}
        rows = list(dishes.values())
        self.assertEqual([x["id"] for x in campus_menu.solver_candidates(payload, rows)], ["b"])
        for planner in (core.plan, solve_enumeration, solve_cp_sat):
            result = planner(payload, rows)
            self.assertEqual([p["ids"] for p in result["plans"]], [["b"]])
        for checker in (core.validate_plan, validate_plan):
            self.assertEqual({key: checker([key], payload, rows)["pass"] for key in dishes},
                             {key: key == "b" for key in dishes})
        for planner in (core.plan, solve_enumeration, solve_cp_sat):
            self.assertEqual(planner({**payload, "prefs": ["noEgg"]}, rows)["plans"], [])

    def test_only_the_formal_catalog_is_annotated(self):
        source = Path("services/api/campus_data")
        with TemporaryDirectory() as temp, patch.dict(os.environ, {
            "NUTRICAMPUS_CAMPUS_DB": str(Path(temp) / "campus.sqlite3"),
        }):
            stats = campus_menu.import_catalog(source / "zjut-20261202.csv", source / "zjut-20261202-sources.csv")
            current = campus_menu.enriched_menu()
            frozen = campus_menu.menu()
        self.assertEqual((stats["imported"], stats["retained_candidates"]), (1197, 282))
        self.assertEqual({d["id"] for d in current}, {d["id"] for d in frozen})
        self.assertTrue(all("spice_evidence" not in d for d in frozen))
        self.assertEqual(Counter(d["canteen"] for d in current if spice.allows_mild(d)),
                         {"家和堂": 341, "养贤府": 632})
        self.assertEqual(Counter(d["spice_evidence"]["level"] for d in current),
                         {"confirmed": 12, "reference": 1176, "unknown": 9})
        self.assertTrue(all(d["spicy"] is None for d in current if d["spice_evidence"]["level"] == "reference"))

    def test_mild_form_and_agent_swap_over_http(self):
        class Handler(APIHandler):
            menu_mode = "campus"
            integrations = Integrations(solve, validate_plan, model_context.run_with_context, live=True)

            def log_message(self, *args):
                pass

        def post(port, endpoint, payload):
            connection = HTTPConnection("127.0.0.1", port, timeout=15)
            try:
                connection.request("POST", endpoint, json.dumps(payload), {"Content-Type": "application/json"})
                response = connection.getresponse()
                result = json.loads(response.read())
                self.assertEqual(response.status, 200, result)
                self.assertEqual((result["status"], result.get("backend")), ("ok", "cp_sat"), result)
                return result
            finally:
                connection.close()

        source = Path("services/api/campus_data")
        with TemporaryDirectory() as temp, patch.dict(os.environ, {
            "NUTRICAMPUS_CAMPUS_DB": str(Path(temp) / "campus.sqlite3"),
        }), patch.object(workflow, "ModelClient", ModelDouble), patch(
            "services.api.server.config.text_model_configured", return_value=True
        ), ThreadingHTTPServer(("127.0.0.1", 0), Handler) as api:
            campus_menu.import_catalog(source / "zjut-20261202.csv", source / "zjut-20261202-sources.csv")
            warmup()
            rows = campus_menu.enriched_menu()
            thread = Thread(target=api.serve_forever)
            thread.start()
            try:
                conditions = {"canteen": "家和堂", "budget_fen": 2000, "taste": "mild"}
                initial = post(api.server_port, "/api/plan", conditions)
                plate = next(p for p in initial["plans"] if any(d["category"] == "配菜" for d in p["items"]))
                side = next(d["id"] for d in plate["items"] if d["category"] == "配菜")
                chat = post(api.server_port, "/api/chat", {
                    **conditions, "previous_ids": plate["ids"], "text": "保留主食，保留蔬菜，换一道配菜",
                })
                self.assertEqual(chat["confirmed_conditions"]["taste"], "mild")
                self.assertIn(side, chat["confirmed_conditions"]["excluded_ids"])
                swapped = chat["plans"][0]
                self.assertNotIn(side, swapped["ids"])
                self.assertTrue(any(d["category"] == "配菜" for d in swapped["items"]))
                self.assertTrue(set(plate["ids"]) - {side} <= set(swapped["ids"]))
                print(f"HTTP/CP-SAT {plate['price_fen']} {plate['ids']} -> {swapped['price_fen']} {swapped['ids']}")
                self.assertTrue(any(e["node"] == "Review" and e["status"] == "completed" for e in chat["events"]))
                for result in (initial, chat):
                    for plan in result["plans"]:
                        self.assertLessEqual(plan["price_fen"], 2000)
                        self.assertTrue(all(spice.allows_mild(d) for d in plan["items"]))
                        self.assertTrue(validate_plan(plan["ids"], result["confirmed_conditions"], rows)["pass"])
            finally:
                api.shutdown()
                thread.join(timeout=10)
