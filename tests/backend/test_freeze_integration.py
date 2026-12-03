"""A-owned tests of egress, solver events and the product knowledge endpoint."""
from copy import deepcopy
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
from threading import Thread
import unittest
from unittest.mock import patch

from agents import workflow
from agents.model import ModelClient
from services.api import core, knowledge
from services.api.integrations import Integrations
from services.api.server import APIHandler


SETTINGS = {"NUTRICAMPUS_AGENT_MODULE": "agents", "NUTRICAMPUS_ENABLE_LIVE": "1",
            "MODEL_API_KEY": "test-double", "MODEL_BASE_URL": "https://example.invalid",
            "TEXT_MODEL_ID": "test-double"}


class SupervisorDouble:
    ready = True
    runtime_mode = "rule"

    def __init__(self):
        self.requests = []

    def complete(self, prompt, data):
        self.requests.append((prompt, deepcopy(data)))
        if prompt == workflow.SUPERVISOR_PROMPT:
            return {"updates": {"canteen": "二食堂"}, "exclude_ids": []}
        return {"reasons": ["配方与营养仍需按来源确认。"] * len(data["plans"])}


class FreezeIntegrationTests(unittest.TestCase):
    def test_full_catalog_stays_local_and_solver_events_reach_chat(self):
        client = SupervisorDouble()
        source = list(core._demo_rows())
        rows = [*source, *(dict(source[0], id=f"other-{i}", name=f"本地菜{i}") for i in range(1170))]
        keep = next(d for d in source if d["canteen"] == "二食堂" and d["category"] == "主食")
        payload = {"text": f"在二食堂保留{keep['name']}，预算十五元",
                   "budget_fen": 1500, "previous_ids": [keep["id"]],
                   "extra": [row["id"] for row in rows]}
        with patch.dict(os.environ, SETTINGS), patch.object(workflow, "ModelClient", return_value=client):
            result = Integrations.from_environment().chat(payload, rows, True)

        self.assertEqual((result["status"], result["mode"]), ("ok", "rule"))
        sent = client.requests[0][1]
        self.assertLessEqual(len(sent["menu"]), 24)
        self.assertIn(keep["id"], [row["id"] for row in sent["menu"]])
        self.assertEqual(sent["canteens"], ["一食堂", "二食堂"])
        self.assertNotIn("extra", sent["conditions"])
        self.assertTrue(all(set(row) == {"id", "name", "category", "canteen"} for row in sent["menu"]))
        self.assertNotIn("menu", client.requests[1][1])
        self.assertIn(keep["id"], result["plans"][0]["ids"])
        nodes = [item["node"] for item in result["events"]]
        self.assertLess(nodes.index("Planning"), nodes.index("solve"))
        self.assertLess(nodes.index("solve"), nodes.index("Review"))

    def test_formal_knowledge_corpus_preserves_citations_and_abstentions(self):
        rows = knowledge.load_corpus()
        self.assertEqual(len({row["id"] for row in rows}), 9)
        self.assertTrue(all(row["professional_approval"] is False for row in rows))
        self.assertNotIn("KB-ALLERGEN-001", {row["id"] for row in rows})
        self.assertNotIn("KB-COMP-001", {row["id"] for row in rows})
        client = ModelClient(env={})
        result = knowledge.answer("校园日常饮食为什么强调食物多样？", client=client)
        self.assertEqual(result["citations"], ["KB-DIET-001"])
        self.assertEqual(result["sources"][0]["source_access_status"], "http_verified_tls_warning")
        self.assertIs(result["sources"][0]["professional_approval"], False)
        result = knowledge.answer("菜单没写配料时，能否保证菜品完全不含鸡蛋？", client=client)
        self.assertTrue(result["abstained"])
        self.assertEqual(result["citations"], [])

    def test_product_knowledge_route_abstains_on_empty_approved_corpus(self):
        class Handler(APIHandler):
            pass

        with patch.dict(os.environ, SETTINGS), patch("services.api.knowledge.load_corpus", return_value=[]), \
                patch("services.api.knowledge.ModelClient", side_effect=AssertionError("no approved evidence")):
            Handler.integrations = Integrations.from_environment()
            with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        conn.request("POST", "/api/knowledge", json.dumps({"question": "怎样选蔬菜？"}),
                                     {"Content-Type": "application/json"})
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200)
                        result = json.loads(response.read())
                        self.assertEqual((result["mode"], result["abstained"]), ("rule", True))
                        self.assertEqual(result["sources"], [])
                        self.assertEqual(result["citations"], [])
                        self.assertIn("不足", result["answer"])
                    finally:
                        conn.close()
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
