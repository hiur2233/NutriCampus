"""B multi-turn acceptance via the actual campus HTTP handler; model double only."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from agents import workflow
from services.api import campus_menu, core, model_context
from services.api.integrations import Integrations
from services.api.optimization import solve, validate_plan, warmup
from services.api.server import APIHandler


class ModelDouble:
    ready = True
    runtime_mode = "rule"

    def complete(self, prompt, context):
        if prompt == workflow.SUPERVISOR_PROMPT:
            return {"needs_clarification": True, "question": "请确认目标菜品。"}
        return {"reasons": ["搭配能提供不同类别的食物。"] * len(context["plans"])}


class RejectedReviewDouble(ModelDouble):
    runtime_mode = "live_model"  # Exercise the downgrade from live without a provider call.

    def complete(self, prompt, context):
        if prompt == workflow.REVIEW_PROMPT:
            return {"reasons": ["含蛋白质30克"] * len(context["plans"])}
        return super().complete(prompt, context)


class CampusDialogueTest(unittest.TestCase):
    def test_both_noodle_ids_then_swap_again_and_reduce_budget(self):
        self.run_campus_dialogues(ModelDouble)

    def test_second_swap_keeps_three_checked_plates_when_review_is_rejected(self):
        self.run_campus_dialogues(RejectedReviewDouble)

    def run_campus_dialogues(self, second_turn_model):
        class Handler(APIHandler):
            menu_mode = "campus"
            integrations = Integrations(solve, validate_plan, model_context.run_with_context, live=True)

            def log_message(self, *args):
                pass

        with TemporaryDirectory() as temp:
            db = Path(temp) / "campus.sqlite3"
            root = Path("services/api/campus_data")
            campus_menu.import_catalog(root / "zjut-20261202.csv",
                                       root / "zjut-20261202-sources.csv", path=db)
            with patch.dict("os.environ", {"NUTRICAMPUS_CAMPUS_DB": str(db)}), \
                    patch("agents.workflow.ModelClient", ModelDouble), \
                    patch("services.api.server.config.text_model_configured", return_value=True), \
                    ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
                rows = campus_menu.menu()
                self.assertEqual(len(rows), 1197)
                warmup()
                thread = Thread(target=server.serve_forever)
                thread.start()
                try:
                    self.check_dialogues(server.server_port, rows, second_turn_model)
                finally:
                    server.shutdown()
                    thread.join()

    def check_dialogues(self, port, rows, second_turn_model):
        base = {"canteen": "家和堂", "budget_fen": 3000, "taste": "all", "prefs": []}
        egg = "FOOD-20261202-0001"
        campus = [dish for dish in rows if dish["canteen"] == base["canteen"]]
        veg = next(dish["id"] for dish in campus if dish["category"] == "蔬菜")
        noodles = [dish["id"] for dish in campus if dish["name"] == "南昌拌粉"]
        self.assertCountEqual(noodles, ["FOOD-20261202-0012", "FOOD-20261202-0367"])
        for lock in noodles:
            with self.subTest(lock=lock):
                initial = [lock, egg, veg]
                self.assertTrue(core.validate_plan(initial, base, rows)["pass"])
                first = self.chat(port, {
                    **base, "previous_ids": initial,
                    "text": "保留南昌拌粉，把煎蛋换成另一道配菜。",
                })
                self.assert_checked(first, rows, lock, {egg}, 3000)
                before = first["plans"][0]
                side = next(dish for dish in before["items"] if dish["category"] == "配菜")
                confirmed = first["confirmed_conditions"]
                next_conditions = {
                    **{field: value for field, value in confirmed.items() if field != "required_ids"},
                    "recommendation_context": {"required_ids": confirmed["required_ids"]},
                    "previous_ids": before["ids"],
                }
                with patch("agents.workflow.ModelClient", second_turn_model):
                    second = self.chat(port, {
                        **next_conditions, "text": f"预算降到25元，把{side['name']}换成另一道配菜。",
                    })
                review_rejected = second_turn_model is RejectedReviewDouble
                self.assert_checked(second, rows, lock, {egg, side["id"]}, 2500,
                                    status="degraded" if review_rejected else "ok")
                if review_rejected:
                    self.assertEqual((second["mode"], len(second["plans"])), ("rule", 3))
                    self.assertNotIn(second.get("termination"), ("timeout", "feasible_timeout"))
                    self.assertTrue(all("已按本轮确认条件复核" in plate["reason"] for plate in second["plans"]))
                    self.assertTrue(any(event["node"] == "Review" and event["status"] == "failed"
                                        for event in second["events"]))
                print(f"{lock}: {[p['price_fen'] for p in first['plans']]} → "
                      f"{[p['price_fen'] for p in second['plans']]}")
                no_solution = self.chat(port, {**next_conditions, "text": "预算降到1元。"})
                self.assertEqual((no_solution["status"], no_solution["plans"]), ("infeasible", []))

    def chat(self, port, payload):
        conn = HTTPConnection("127.0.0.1", port, timeout=12)
        try:
            conn.request("POST", "/api/chat", json.dumps(payload), {"Content-Type": "application/json"})
            response = conn.getresponse()
            result = json.loads(response.read())
            self.assertEqual(response.status, 200, result)
            return result
        finally:
            conn.close()

    def assert_checked(self, result, rows, lock, excluded, budget, *, status="ok"):
        self.assertEqual((result["status"], result["backend"]), (status, "cp_sat"), result)
        conditions = result["confirmed_conditions"]
        self.assertEqual(conditions["required_ids"], [lock])
        self.assertEqual(set(conditions["excluded_ids"]), excluded)
        self.assertEqual((conditions["canteen"], conditions["budget_fen"], conditions["prefs"], conditions["taste"]),
                         ("家和堂", budget, [], "all"))
        self.assertTrue(result["plans"])
        for plate in result["plans"]:
            self.assertIn(lock, plate["ids"])
            self.assertFalse(excluded.intersection(plate["ids"]))
            self.assertTrue(any(dish["category"] == "配菜" for dish in plate["items"]))
            check = core.validate_plan(plate["ids"], conditions, rows, required_ids=[lock])
            self.assertEqual((check["pass"], check["price_fen"]), (True, plate["price_fen"]))
