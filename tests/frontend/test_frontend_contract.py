"""TASK-011 static and HTTP integration checks using the Python standard library."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from services.api.integrations import Integrations
from services.api.server import APIHandler


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps" / "web"


class FrontendHTTPTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from http.server import ThreadingHTTPServer

        cls.temp = tempfile.TemporaryDirectory()
        cls.previous_db = os.environ.get("NUTRICAMPUS_DB")
        os.environ["NUTRICAMPUS_DB"] = str(Path(cls.temp.name) / "frontend-test.sqlite3")
        APIHandler.web_dir = WEB.resolve()
        APIHandler.integrations = Integrations()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), APIHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        if cls.previous_db is None:
            os.environ.pop("NUTRICAMPUS_DB", None)
        else:
            os.environ["NUTRICAMPUS_DB"] = cls.previous_db
        cls.temp.cleanup()

    def request(self, path: str, *, payload: dict | None = None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"} if data is not None else {}
        request = Request(self.base + path, data=data, headers=headers)
        with urlopen(request, timeout=8) as response:
            body = response.read()
            content_type = response.headers.get_content_type()
            return response.status, content_type, body

    def test_page_assets_are_served_same_origin(self):
        status, content_type, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertEqual(content_type, "text/html")
        html = body.decode("utf-8")
        self.assertIn("校园配餐工作台", html)
        self.assertIn('id="conditions-form"', html)
        self.assertIn('id="chat-form"', html)
        self.assertIn("真实事件时间线", html)

        for path, expected_type in (
            ("/styles.css", "text/css"),
            ("/app.js", "text/javascript"),
            ("/api-adapter.js", "text/javascript"),
            ("/mock-contract.json", "application/json"),
        ):
            status, content_type, body = self.request(path)
            self.assertEqual(status, 200, path)
            self.assertEqual(content_type, expected_type, path)
            self.assertGreater(len(body), 1000)

    def test_frontend_uses_contract_endpoints_without_fake_execution(self):
        javascript = (WEB / "app.js").read_text(encoding="utf-8")
        adapter = (WEB / "api-adapter.js").read_text(encoding="utf-8")
        self.assertIn('from "./api-adapter.js"', javascript)
        self.assertIn('requestJSON("/api/status")', adapter)
        self.assertIn('requestJSON("/api/menu")', adapter)
        self.assertIn('requestJSON("/api/plan"', adapter)
        self.assertIn('requestJSON("/api/chat"', adapter)
        self.assertIn('fetch("/api/menu-preview"', adapter)
        self.assertIn("事件内容直接来自服务端响应", javascript)
        self.assertIn("页面不会生成模拟结果", javascript)
        self.assertNotIn("setTimeout(() => renderEvents", javascript)

    def test_mock_fixture_matches_public_contract(self):
        public_fixture = json.loads((ROOT / "contracts" / "mock.json").read_text(encoding="utf-8"))
        web_fixture = json.loads((WEB / "mock-contract.json").read_text(encoding="utf-8"))
        self.assertEqual(web_fixture, public_fixture)
        lock = public_fixture["plan"]["request"]["recommendation_context"]["required_ids"]
        self.assertEqual(public_fixture["plan"]["response"]["confirmed_conditions"]["required_ids"], lock)
        self.assertTrue(all(set(lock).issubset(plan["ids"]) for plan in public_fixture["plan"]["response"]["plans"]))
        self.assertEqual(public_fixture["chat"]["response"]["confirmed_conditions"]["excluded_ids"], ["demo-combo"])

    def test_extended_product_views_are_present(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        for marker in (
            'data-view-panel="overview"',
            'id="menu-image-input"',
            'id="draft-result"',
            'data-view-panel="decision"',
            'id="adapter-mode-toggle"',
            'id="menu-floor"',
            'id="menu-result-summary"',
            'id="decision-pipeline"',
            'id="reset-conversation"',
            "浙江工业大学",
        ):
            self.assertIn(marker, html)

    def test_plan_chat_and_menu_are_available(self):
        _, _, menu_body = self.request("/api/menu")
        menu = json.loads(menu_body)
        self.assertGreater(len(menu["dishes"]), 0)
        canteen = menu["dishes"][0]["canteen"]

        payload = {
            "budget_fen": 2500,
            "canteen": canteen,
            "taste": "all",
            "goal": "balanced",
            "prefs": [],
            "excluded_ids": [],
            "previous_ids": [],
            "recommendation_context": {"recent_plan_ids": [], "required_ids": []},
        }
        status, content_type, body = self.request("/api/plan", payload=payload)
        self.assertEqual(status, 200)
        self.assertEqual(content_type, "application/json")
        result = json.loads(body)
        self.assertIn(result["status"], {"ok", "infeasible"})
        for key in ("plans", "events", "warnings", "mode"):
            self.assertIn(key, result)
        self.assertIn("confirmed_conditions", result)
        self.assertEqual(result["confirmed_conditions"]["required_ids"], [])
        if result["plans"]:
            plan = result["plans"][0]
            self.assertLessEqual(plan["price_fen"], payload["budget_fen"])
            self.assertTrue(plan["ids"])
            self.assertIn("nutrition", plan)

        chat = dict(payload, text="换掉配菜")
        chat["previous_ids"] = result["plans"][0]["ids"] if result["plans"] else []
        status, _, body = self.request("/api/chat", payload=chat)
        self.assertEqual(status, 200)
        chat_result = json.loads(body)
        self.assertIn(chat_result["status"], {"ok", "infeasible", "needs_clarification", "degraded"})
        self.assertIn("events", chat_result)

    def test_invalid_budget_returns_contract_error(self):
        with self.assertRaises(HTTPError) as raised:
            self.request("/api/plan", payload={"budget_fen": 0})
        self.assertEqual(raised.exception.code, 400)
        error = json.loads(raised.exception.read())
        self.assertEqual(error["error"]["code"], "INVALID_INPUT")
        self.assertTrue(error["error"]["message"])

    def test_responsive_and_accessible_markers(self):
        css = (WEB / "styles.css").read_text(encoding="utf-8")
        html = (WEB / "index.html").read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 820px)", css)
        self.assertIn("@media (max-width: 480px)", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn('aria-live="polite"', html)
        self.assertIn('class="skip-link"', html)
        self.assertIn('aria-labelledby="conditions-title"', html)
        self.assertIn('role="alert"', html)
        self.assertIn('aria-labelledby="overview-title"', html)
        self.assertIn('aria-labelledby="decision-title"', html)
        self.assertIn('accept="image/jpeg,image/png"', html)
        javascript = (WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn("const MENU_PAGE_SIZE = 40", javascript)
        self.assertIn("function interpretRequest", javascript)
        self.assertIn("function renderDecisionLab", javascript)
        self.assertIn("function diagnoseNoSolution", javascript)
        self.assertIn("ingredient_unknown", javascript)
        self.assertIn("pipeline-stage", javascript)
        self.assertIn("function dishFloor", javascript)
        self.assertIn("price_unit", javascript)
        self.assertIn("review_state", javascript)
        self.assertIn("menu_mode", javascript)
        self.assertIn("confirmed_conditions", javascript)
        self.assertIn("previous_ids", javascript)
        self.assertIn("plan-degraded", javascript)
        self.assertIn("recommendation_context", javascript)
        self.assertIn("recent_plan_ids", javascript)
        self.assertIn("required_ids", javascript)
        self.assertIn("recordDisplayedPlans", javascript)
        self.assertIn("toggle-required", javascript)
        self.assertIn("function hasUsablePlans", javascript)
        self.assertIn("function degradedInfo", javascript)
        self.assertIn("Review 解释降级", javascript)
        self.assertIn("data-swap-plan-index", javascript)
        self.assertIn("不是完整的模型成功调用", javascript)


if __name__ == "__main__":
    unittest.main()
