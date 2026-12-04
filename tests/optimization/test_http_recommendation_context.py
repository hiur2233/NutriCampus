"""Exercise A HTTP and B Planning against the published SQLite campus snapshot."""
from dataclasses import replace
from contextlib import closing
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
from services.api import campus_menu, core, model_context
from services.api.integrations import Integrations
from services.api.optimization import solve, validate_plan
from services.api.optimization import solver
from services.api.optimization.budget_policy import solve_budget
from services.api.server import APIHandler


BASE = {"canteen": "家和堂", "budget_fen": 3000, "taste": "all", "prefs": []}
EGG = "FOOD-20261202-0001"


class SupervisorDouble:
    ready = True
    runtime_mode = "live_model"

    def complete(self, prompt, data):
        if prompt == workflow.SUPERVISOR_PROMPT:
            return {"needs_clarification": True, "question": "请确认菜品。"}
        return {"reasons": ["食物类别丰富，份量请向窗口确认。"] * len(data["plans"])}


class CampusContextHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        target = Path(temp.name) / "campus.sqlite3"
        campus_menu.import_catalog(Path("services/api/campus_data/zjut-20261202.csv"),
                                  Path("services/api/campus_data/zjut-20261202-sources.csv"), path=target)
        env = patch.dict(os.environ, {"NUTRICAMPUS_CAMPUS_DB": str(target)})
        env.start()
        cls.addClassCleanup(env.stop)
        cls.rows = campus_menu.menu()
        cls.inventory = {row["id"]: row for row in cls.rows}
        cls.campus_size = len(cls.rows)
        solver.warmup()

    def setUp(self):
        class Handler(APIHandler):
            menu_mode = "campus"
            integrations = Integrations(solve, validate_plan, model_context.run_with_context, live=True)

            def log_message(self, *args):
                pass

        self.handler = Handler
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.port = server.server_port
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        configured = patch("services.api.server.config.text_model_configured", return_value=True)
        configured.start()
        self.addCleanup(configured.stop)

    def post(self, changes=(), *, path="/api/plan"):
        payload = {**BASE, **dict(changes)}
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=12)) as connection:
            connection.request("POST", path, json.dumps(payload), {"Content-Type": "application/json"})
            response = connection.getresponse()
            return response.status, json.loads(response.read())

    def assert_checked(self, result, *, backend="cp_sat"):
        self.assertEqual(result["backend"], backend)
        payload = result["confirmed_conditions"]
        for plan in result["plans"]:
            check = core.validate_plan(plan["ids"], payload, self.rows, required_ids=payload["required_ids"])
            self.assertEqual((check["pass"], check["price_fen"]), (True, plan["price_fen"]))
            self.assertTrue(all(item["available"] is None and item["egg"] is None for item in plan["items"]))

    def test_a_five_distinct_primary_recommendations(self):
        self.assertEqual(self.campus_size, 1197)
        history, names = [], []
        for _ in range(5):
            code, result = self.post({"recommendation_context": {"recent_plan_ids": history}})
            self.assertEqual((code, result["status"], result["policy"]), (200, "ok", "budget_first_v2"))
            self.assert_checked(result)
            plan = result["plans"][0]
            names.append(tuple(sorted("".join(item["name"].split()) for item in plan["items"])))
            history.extend(p["ids"] for p in result["plans"])
        self.assertEqual(len(set(names)), 5, names)
        print("A CP-SAT first plans:", json.dumps(names, ensure_ascii=False))

    def test_b_explicit_lock_in_every_plan(self):
        lock = next(row["id"] for row in self.rows if row["canteen"] == BASE["canteen"]
                    and row["category"] == "主食" and row["price_fen"] <= 300)
        _, result = self.post({"recommendation_context": {"required_ids": [lock]}})
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["confirmed_conditions"]["required_ids"], [lock])
        self.assert_checked(result)
        self.assertTrue(all(lock in plan["ids"] for plan in result["plans"]))

    def test_c_agent_preserves_exact_current_noodle_id_and_excludes_egg(self):
        noodles = [row for row in self.rows if row["canteen"] == BASE["canteen"] and row["name"] == "南昌拌粉"]
        self.assertGreater(len(noodles), 1)
        self.assertEqual(self.inventory[EGG]["name"], "煎蛋")
        veg = next(row["id"] for row in self.rows if row["canteen"] == BASE["canteen"] and row["category"] == "蔬菜")
        with patch("agents.workflow.ModelClient", SupervisorDouble):
            for noodle in noodles:
                with self.subTest(current=noodle["id"]):
                    previous = [noodle["id"], EGG, veg]
                    self.assertTrue(core.validate_plan(previous, BASE, self.rows)["pass"])
                    code, result = self.post({"previous_ids": previous, "text":
                        "保留南昌拌粉，把煎蛋换成另一道配菜，预算30元以内。"}, path="/api/chat")
                    self.assertEqual((code, result["status"]), (200, "ok"), result)
                    self.assertEqual(result["confirmed_conditions"]["required_ids"], [noodle["id"]])
                    self.assertEqual(result["confirmed_conditions"]["excluded_ids"], [EGG])
                    self.assert_checked(result)
                    self.assertTrue(all(noodle["id"] in p["ids"] and EGG not in p["ids"] for p in result["plans"]))
                    print("C model double:", noodle["id"], [p["price_fen"] for p in result["plans"]])

    def test_d_validation_strict_preferences_and_history_boundaries(self):
        package = next(row["id"] for row in self.rows if row["canteen"] == BASE["canteen"]
                       and row["category"] == "套餐")
        locks = {"required_ids": [package]}
        for path, extra in (("/api/plan", {}), ("/api/chat", {"text": "请配餐"})):
            code, result = self.post({**extra, "excluded_ids": [package], "recommendation_context": locks}, path=path)
            self.assertEqual((code, result["status"], result["plans"]), (200, "needs_clarification", []))
            self.assertIsNone(result["confirmed_conditions"])
            for context in (None, {"required_ids": ["does-not-exist"]}, {"required_ids": [package] * 4},
                            {"recent_plan_ids": [[package]] * 21}, {"recent_plan_ids": [[EGG]]}):
                code, result = self.post({**extra, "recommendation_context": context}, path=path)
                self.assertEqual((code, result["error"]["code"]), (400, "INVALID_INPUT"))
        for extra in ({"budget_fen": 1}, {"prefs": ["noEgg"]}):
            code, result = self.post({**extra, "recommendation_context": locks})
            self.assertEqual((code, result["status"], result["plans"]), (200, "infeasible", []))
        _, result = self.post({"recommendation_context": {"recent_plan_ids": [[package]] * 19 + [["obsolete"]]},
                               "previous_ids": [EGG], "excluded_ids": [EGG]})
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["recent_plate_count"], 1)
        self.assertEqual(result["confirmed_conditions"]["required_ids"], [])
        self.assert_checked(result)

    def test_d_timeouts_and_fallback_keep_applied_constraints(self):
        lock = next(d["id"] for d in self.rows if d["name"] == "南昌拌粉" and d["canteen"] == BASE["canteen"])
        payload = {"recommendation_context": {"required_ids": [lock]}, "excluded_ids": [EGG]}
        def timeout(conditions, dishes, *, recommendation_context):
            return solve_budget(conditions, dishes, time_limit_s=0.000001,
                                recommendation_context=recommendation_context)
        service = self.handler.integrations
        self.handler.integrations = replace(service, solver=timeout)
        _, result = self.post(payload)
        self.assertEqual((result["status"], result["termination"], result["plans"]), ("degraded", "timeout", []))

        def incumbent(conditions, dishes, *, recommendation_context):
            result = solve(conditions, dishes, recommendation_context=recommendation_context)
            result["status"], result["diagnostics"]["termination"] = "degraded", "feasible_timeout"
            return result
        self.handler.integrations = replace(service, solver=incumbent)
        with patch("agents.workflow.ModelClient", SupervisorDouble):
            _, result = self.post({**payload, "text": "预算25元，其他条件不变。"}, path="/api/chat")
        self.assertEqual((result["status"], result["termination"]), ("degraded", "feasible_timeout"))
        self.assertEqual(result["confirmed_conditions"]["budget_fen"], 2500)
        self.assertTrue(result["plans"])
        self.assert_checked(result)

        def unavailable(*args, **kwargs):
            raise RuntimeError("optimizer unavailable")

        def drops_lock(conditions, dishes, **kwargs):
            return core.plan({**conditions, "excluded_ids": [EGG, lock]}, dishes)

        for bad_solver in (unavailable, drops_lock):
            with self.subTest(fallback=bad_solver.__name__):
                self.handler.integrations = replace(service, solver=bad_solver)
                _, result = self.post(payload)
                self.assertEqual(result["status"], "ok")
                self.assertEqual(result["events"][0]["status"], "failed")
                self.assertTrue(result["plans"])
                for plan in result["plans"]:
                    self.assertTrue(core.validate_plan(plan["ids"], BASE | {"excluded_ids": [EGG]}, self.rows,
                                                       required_ids=[lock])["pass"])
