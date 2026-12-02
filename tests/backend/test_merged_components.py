"""Exercise the merged B–D entry points via A's HTTP server."""
import http.client
from http.server import ThreadingHTTPServer
from importlib.util import find_spec
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from services.api import core
from services.api.integrations import Integrations
from services.api.server import APIHandler


ROOT = Path(__file__).resolve().parents[2]


class LocalModelDouble:
    ready = True
    runtime_mode = "rule"

    def __init__(self):
        self.calls = 0

    def complete(self, system, data):
        self.calls += 1
        if self.calls == 1:
            return {"updates": {"canteen": "二食堂", "taste": "mild"}, "add_prefs": [], "exclude_ids": []}
        reason = "主食、配菜和蔬菜可共同构成多样用餐选择，份量与配方需向窗口确认。"
        return {"reasons": [reason for _ in data["plans"]]}


class MergedComponentTest(unittest.TestCase):
    def test_merged_backend_workflow_and_frontend(self):
        class Handler(APIHandler):
            web_dir = ROOT / "apps/web"

        model = LocalModelDouble()
        with TemporaryDirectory() as folder, patch.dict(os.environ, {
            "NUTRICAMPUS_DB": str(Path(folder) / "isolated.sqlite3"),
            "NUTRICAMPUS_AGENT_MODULE": "agents",
            "NUTRICAMPUS_OPTIMIZER_MODULE": "services.api.optimization",
            "NUTRICAMPUS_ENABLE_LIVE": "1",
            "MODEL_API_KEY": "test-double",
            "MODEL_BASE_URL": "https://example.invalid",
            "TEXT_MODEL_ID": "test-double",
            "VISION_MODEL_ID": "",
        }), patch("agents.workflow.ModelClient", return_value=model):
            Handler.integrations = Integrations.from_environment()
            with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    self.check(server.server_port, model)
                finally:
                    server.shutdown()
                    thread.join(timeout=5)

    def check(self, port, model):
        def request(path, payload=None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
            try:
                body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
                conn.request("GET" if body is None else "POST", path, body, {"Content-Type": "application/json"})
                response = conn.getresponse()
                data = response.read()
                if response.getheader("Content-Type").startswith("application/json"):
                    data = json.loads(data)
                return response.status, data
            finally:
                conn.close()

        self.assertEqual(request("/")[0], 200)
        status, menu = request("/api/menu")
        self.assertEqual(status, 200)
        dishes = menu["dishes"]
        self.assertEqual(len(dishes), 27)
        self.assertTrue(all(d["origin"] == "demo" for d in dishes))

        payload = {"budget_fen": 2000, "prefs": ["noEgg"]}
        status, plan = request("/api/plan", payload)
        self.assertEqual((status, plan["status"]), (200, "ok"))
        engine = "cp_sat:" if find_spec("ortools") else "enumeration:"
        self.assertTrue(any(e["status"] == "completed" and engine in e["detail"] for e in plan["events"]))
        self.assertTrue(plan["plans"])
        for item in plan["plans"]:
            check = core.validate_plan(item["ids"], payload, dishes)
            self.assertEqual((check["pass"], check["price_fen"]), (True, item["price_fen"]))

        status, chat = request("/api/chat", {"text": "不吃辣，在二食堂吃", "budget_fen": 2000})
        self.assertEqual((status, chat["status"], chat["mode"]), (200, "ok", "rule"))
        self.assertEqual(model.calls, 2)
        self.assertTrue(any(e["node"] == "Review" and e["status"] == "completed" for e in chat["events"]))
        self.assertTrue(chat["plans"])
        self.assertTrue(all(d["canteen"] == "二食堂" and d["spicy"] is False
                            for p in chat["plans"] for d in p["items"]))
        status, preview = request("/api/menu-preview", {})
        self.assertEqual((status, preview["error"]["code"]), (503, "VISION_UNAVAILABLE"))
