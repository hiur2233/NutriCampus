import http.client
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from services.api.server import APIHandler


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        env = patch.dict(os.environ, {"NUTRICAMPUS_DB": str(Path(directory.name) / "test.sqlite3"),
                                     "MODEL_API_KEY": ""})
        env.start()
        cls.addClassCleanup(env.stop)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), APIHandler)
        thread = threading.Thread(target=cls.server.serve_forever)
        thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, body=None, mime="application/json", *, length=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            headers = {"Content-Type": mime}
            if length is not None:
                headers["Content-Length"] = str(length)
            conn.request("GET" if body is None else "POST", path, body, headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_menu_plan_and_hard_constraints(self):
        status, menu = self.request("/api/menu")
        self.assertEqual(status, 200)
        dishes = {d["id"]: d for d in menu["dishes"]}
        self.assertEqual(len(dishes), 27)
        status, result = self.request("/api/plan", b'{"budget_fen":1500,"prefs":["noEgg"]}')
        self.assertEqual(status, 200)
        self.assertTrue(result["plans"])
        for plan in result["plans"]:
            self.assertLessEqual(plan["price_fen"], 1500)
            self.assertEqual(sum(dishes[i]["price_fen"] for i in plan["ids"]), plan["price_fen"])
            self.assertTrue(all(dishes[i]["egg"] is False for i in plan["ids"]))
        self.assertEqual(result["events"][-1]["status"], "completed")
        self.assertEqual(self.request("/api/plan", b'{"budget_fen":1}')[1]["status"], "infeasible")

    def test_error_handling_and_degradation(self):
        self.assertFalse(self.request("/api/status")[1]["model_configured"])
        for raw in (b"null", b"[]", b"{", b'{"budget_fen":false}'):
            self.assertEqual(self.request("/api/plan", raw)[0], 400)
        self.assertEqual(self.request("/api/plan", b"{}", "text/plain")[0], 415)
        # The server rejects the declared size before reading the body.
        self.assertEqual(self.request("/api/plan", b"", length=131073)[0], 413)
        self.assertEqual(self.request("/api/chat", b"{}")[0], 400)
        self.assertEqual(self.request("/api/chat", b'{"text":"swap"}')[1]["status"], "needs_clarification")
        self.assertEqual(self.request("/api/menu-preview", b"")[0], 503)

    def test_ambiguous_json_does_not_reach_solver(self):
        for raw in (b'{"budget_fen":1,"budget_fen":2000}',
                    b'{"text":"swap","extra":NaN}',
                    b'{"text":"swap","extra":Infinity}'):
            with self.subTest(raw=raw), patch("services.api.server.core.plan") as solve:
                status, result = self.request("/api/plan", raw)
                self.assertEqual(status, 400)
                self.assertEqual(result["error"]["code"], "INVALID_INPUT")
                solve.assert_not_called()

    def test_contract_fields_and_exclusions(self):
        status, result = self.request("/api/plan", json.dumps({
            "budget_fen": 2000, "canteen": "二食堂", "taste": "mild",
            "excluded_ids": ["b4"], "goal": "strength"
        }, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(status, 200)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["mode"], "rule")
        self.assertIsInstance(result["warnings"], list)
        for plan in result["plans"]:
            self.assertTrue({"ids", "title", "items", "price_fen", "reason", "nutrition"} <= plan.keys())
            self.assertNotIn("b4", plan["ids"])
            self.assertTrue(all(d["canteen"] == "二食堂" and d["spicy"] is False
                                and d["available"] for d in plan["items"]))
            self.assertEqual(plan["nutrition"]["method"], "template_demo")

