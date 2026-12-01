"""Real loopback HTTP checks with synthetic component inputs."""
import csv
import http.client
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from services.api import config, core
from services.api.integrations import Integrations
from services.api.server import APIHandler


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.db = self.root / "menu.sqlite3"
        env = patch.dict(os.environ, {"NUTRICAMPUS_DB": str(self.db), "MODEL_API_KEY": "fixture",
                                      "MODEL_BASE_URL": "https://example.invalid",
                                      "TEXT_MODEL_ID": "fixture", "VISION_MODEL_ID": "fixture"})
        env.start()
        self.addCleanup(env.stop)

    def start(self, integrations, web=None):
        class Handler(APIHandler):
            def log_message(self, *args):
                pass

        Handler.integrations = integrations
        Handler.web_dir = web
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = server.server_port
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

    def request(self, path, body=None, mime="application/json"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request("GET" if body is None else "POST", path, body, {"Content-Type": mime})
            response = conn.getresponse()
            data = response.read()
            if response.getheader("Content-Type").startswith("application/json"):
                data = json.loads(data)
            return response.status, data
        finally:
            conn.close()

    def test_same_origin_asset_agent_and_optimizer(self):
        web = self.root / "dist"
        web.mkdir()
        (web / "index.html").write_text("<h1>fixture</h1>", encoding="utf8")
        (self.root / "outside.html").write_text("outside", encoding="utf8")
        calls = []

        def solve(payload, dishes):
            calls.append("solver")
            result = core.plan(payload, dishes)
            result["plans"][0]["price_fen"] = 1
            result["plans"][0]["items"] = []
            return result

        def agent(payload, solve, menu):
            calls.append("agent")
            result = solve(payload, menu())
            result["mode"] = "live_model"
            return result

        self.start(Integrations(solve, core.validate_plan, agent, live=True), web)
        self.assertEqual(self.request("/"), (200, b"<h1>fixture</h1>"))
        self.assertEqual(self.request("/%2e%2e/outside.html")[0], 404)
        self.assertEqual(self.request("/api/missing")[0], 404)
        dishes = {d["id"]: d for d in self.request("/api/menu")[1]["dishes"]}
        status, result = self.request("/api/chat", b'{"text":"test double","budget_fen":1600}')
        self.assertEqual((status, result["mode"], calls), (200, "live_model", ["agent", "solver"]))
        first = result["plans"][0]
        self.assertEqual(first["items"], [dishes[i] for i in first["ids"]])
        self.assertEqual(first["price_fen"], sum(dishes[i]["price_fen"] for i in first["ids"]))

    def test_optimizer_and_agent_failure(self):
        def unavailable(*args):
            raise TimeoutError("vendor error details")

        self.start(Integrations(unavailable, core.validate_plan, unavailable, live=True))
        status, plan = self.request("/api/plan", b"{}")
        self.assertEqual((status, plan["mode"]), (200, "rule"))
        self.assertTrue(plan["plans"])
        self.assertEqual(plan["events"][0]["status"], "failed")
        status, chat = self.request("/api/chat", b'{"text":"no eggs"}')
        self.assertEqual((status, chat["status"], chat["mode"], chat["plans"]),
                         (200, "degraded", "rule", []))
        self.assertNotIn("vendor error details", str(chat))

    def test_agent_cannot_relax_confirmed_exclusions(self):
        def agent(payload, solve, menu):
            payload["excluded_ids"].clear()
            return solve(payload, menu())

        self.start(Integrations(agent=agent, live=True))
        blocked = [d["id"] for d in core.menu()]
        body = json.dumps({"text": "fixture", "excluded_ids": blocked}).encode()
        self.assertEqual(self.request("/api/chat", body)[1]["status"], "degraded")

    def test_optimizer_validation_failure_keeps_confirmed_exclusions(self):
        dishes = core.menu()
        excluded = core.plan({}, dishes)["plans"][0]["ids"][0]
        attempted = []

        def broken_validator(ids, payload, dishes):
            attempted.append(payload["excluded_ids"][:])
            payload["excluded_ids"].clear()
            raise RuntimeError("validator failed after editing its input")

        self.start(Integrations(core.plan, broken_validator))
        status, result = self.request("/api/plan", json.dumps({"excluded_ids": [excluded]}).encode())
        self.assertEqual((status, result["status"], result["mode"]), (200, "ok", "rule"))
        self.assertEqual(attempted, [[excluded]])
        self.assertEqual(result["events"][0]["status"], "failed")
        self.assertTrue(result["plans"])
        self.assertTrue(all(excluded not in plan["ids"] for plan in result["plans"]))

    def test_preview_is_draft_and_never_imports(self):
        def preview(image, mime):
            self.assertEqual(mime, "image/png")
            return {"status": "draft", "rows": [{"name": "test", "verified": True}], "warnings": []}

        self.start(Integrations(preview=preview, live=True))
        body = (b'--fixture\r\nContent-Disposition: form-data; name="image"; filename="x.png"'
                b'\r\nContent-Type: image/png\r\n\r\n\x89PNG\r\n\x1a\nlocal\r\n--fixture--\r\n')
        before = self.request("/api/menu")
        status, draft = self.request("/api/menu-preview", body, "multipart/form-data; boundary=fixture")
        self.assertEqual(status, 200)
        self.assertIsNone(draft["rows"][0]["price_text"])
        self.assertNotIn("verified", draft["rows"][0])
        self.assertEqual(self.request("/api/menu-preview", b"{}", "application/json")[0], 415)
        self.assertEqual(self.request("/api/menu"), before)

    def test_import_dry_run_and_invalid_replacements(self):
        path = self.root / "menu.csv"
        row = dict(offering_id="local-fixture", name_normalized="synthetic combo", canteen_id="fixture",
                   window_id="fixture", source_ids="fixture-only", available_date="2026-12-01",
                   meal_slot="lunch", reviewer_id="fixture-only", verified_at="2026-12-01T10:00:00+08:00",
                   review_state="verified", record_origin="collected", price_basis="serving",
                   category="combo", availability="available", price_fen="1200", spicy="", egg="",
                   meat="", mushroom="")

        def write(*rows):
            with path.open("w", newline="", encoding="utf8") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(row))
                writer.writeheader()
                writer.writerows(rows)

        write(row)
        self.assertEqual(len(core.read_verified_menu(path)), 1)
        self.assertFalse(self.db.exists())
        self.assertEqual(core.import_menu(path), 1)
        self.start(Integrations())
        self.assertEqual(self.request("/api/menu")[1]["dishes"][0]["origin"], "collected")
        result = self.request("/api/plan", b"{}")[1]
        self.assertEqual(result["plans"][0]["nutrition"]["method"], "unknown")
        self.assertEqual(self.request("/api/plan", b'{"prefs":["noEgg"]}')[1]["status"], "infeasible")
        for rows in ((row, row), (dict(row, review_state="draft"),), (dict(row, available_date="bad"),)):
            write(*rows)
            with self.assertRaises(ValueError):
                core.import_menu(path)
        self.assertEqual([d["id"] for d in core.menu()], ["local-fixture"])

    def test_env_file_precedence_and_safe_default(self):
        path = self.root / ".env"
        path.write_text("API_PORT=9300\nNUTRICAMPUS_ENABLE_LIVE=\nMODEL_API_KEY=ignored\n", encoding="utf8")
        with patch.dict(os.environ, {"API_PORT": "9400", "NUTRICAMPUS_ENABLE_LIVE": ""}):
            config.load_env(path)
            self.assertEqual(os.environ["API_PORT"], "9400")
            self.assertEqual(os.environ["MODEL_API_KEY"], "fixture")
            self.assertFalse(Integrations.from_environment().live)
