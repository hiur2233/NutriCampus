"""Real local baselines using the existing v1 service and V3 demo dishes."""
from contextlib import ExitStack
import http.client
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from services.api import core
from services.api.integrations import Integrations
from services.api.server import APIHandler


def baseline_cases(dishes):
    # Evaluation smoke cases. E owns the formally annotated cases and answer key.
    egg_ids = [d["id"] for d in dishes if d["egg"] is True]
    excludes = [d["id"] for d in dishes if d["canteen"] == "一食堂" and d["category"] == "主食"]
    previous = [d["id"] for d in dishes if d["canteen"] == "一食堂"][:2]
    settings = [
        ("normal", {}, "ok"),
        ("too-low", {"budget_fen": 1}, "infeasible"),
        ("unknown-canteen", {"canteen": "测试用不存在食堂"}, "infeasible"),
        ("no-egg", {"prefs": ["noEgg"], "budget_fen": 1500}, "ok"),
        ("mild-strength", {"taste": "mild", "goal": "strength"}, "ok"),
        ("exclude-egg", {"excluded_ids": egg_ids}, "ok"),
        ("no-staple", {"canteen": "一食堂", "excluded_ids": excludes}, "infeasible"),
        ("previous", {"previous_ids": previous, "canteen": "一食堂"}, "ok"),
    ]
    cases = [{"id": f"enum-{name}", "experiment": "optimization",
              "input": {"payload": payload, "dishes": dishes}, "expected": {"status": status}}
             for name, payload, status in settings]
    failures = [
        ("status", "/api/status", None, "offline", 200, {"api_version": "1", "model_configured": False}, None),
        ("offline-chat", "/api/chat", {"text": "换菜"}, "offline", 200,
         {"status": "needs_clarification", "mode": "rule", "plans": []}, None),
        ("preview-unavailable", "/api/menu-preview", {}, "offline", 503, {}, "VISION_UNAVAILABLE"),
        ("invalid-budget", "/api/plan", {"budget_fen": 0}, "offline", 400, {}, "INVALID_INPUT"),
        ("timeout", "/api/chat", {"text": "换菜"}, "timeout_double", 200,
         {"status": "degraded", "mode": "rule", "plans": []}, None),
    ]
    for name, path, payload, fault, status, fields, code in failures:
        cases.append({"id": f"http-{name}", "experiment": "degradation",
                      "input": {"route": path, "payload": payload, "fault": fault},
                      "expected": {"http_status": status, "body": fields,
                                   **({"error_code": code} if code else {})}})
    return {"version": "v3-demo-smoke-v1", "source": "V3 原型演示菜单及 A 组冒烟场景",
            "split": "smoke", "cases": cases}


def enumeration(request):
    return core.plan(request["payload"], request["dishes"])


class Baseline:
    def __enter__(self):
        self.stack = ExitStack()
        self.servers = {}
        self._dishes = None
        return self

    def __exit__(self, *exc):
        self.stack.close()

    def menu(self):
        if self._dishes is None:
            directory = self.stack.enter_context(TemporaryDirectory(prefix="nutricampus-experiment-"))
            self.env = {"NUTRICAMPUS_DB": str(Path(directory) / "menu.sqlite3"), "MODEL_API_KEY": "",
                        "MODEL_BASE_URL": "", "TEXT_MODEL_ID": "", "VISION_MODEL_ID": ""}
            with patch.dict(os.environ, self.env):
                self._dishes = core.menu()
        return self._dishes

    def _server(self, fault):
        if fault in self.servers:
            return self.servers[fault]
        if fault not in ("offline", "timeout_double"):
            raise ValueError("baseline supports offline and timeout_double only")

        class LocalHandler(APIHandler):
            def log_message(self, fmt, *args):
                pass

        if fault == "timeout_double":
            def timeout(*args):
                raise TimeoutError("controlled test double")

            class TimeoutIntegration(Integrations):
                def chat(self, payload, dishes, configured):
                    # Simulate the configured path without loading real credentials.
                    return super().chat(payload, dishes, configured=True)

            LocalHandler.integrations = TimeoutIntegration(agent=timeout, live=True)
        server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.stack.callback(server.server_close)
        self.stack.callback(thread.join)
        self.stack.callback(server.shutdown)
        self.servers[fault] = server
        return server

    def http(self, request):
        # Initialize the isolated menu database before the request thread starts.
        self.menu()
        server = self._server(request["fault"])
        payload = request["payload"]
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        try:
            with patch.dict(os.environ, self.env):
                conn.request("GET" if body is None else "POST", request["route"], body,
                             {"Content-Type": "application/json"})
                response = conn.getresponse()
                return {"http_status": response.status, "body": json.loads(response.read())}
        finally:
            conn.close()

