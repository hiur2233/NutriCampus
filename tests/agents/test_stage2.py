"""Stage two regression. All simulated transports stay local."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from agents.experiments import intent_rules, intent_llm, workflow_single_llm
from agents.model import ModelClient, ModelError
from agents.rag import answer, load_approved, retrieve
from agents.vision import preview

SNIPPET = {
    "id": "KB-TEST-FOOD", "source_id": "SRC-TEST",
    "title": "食物类别教学测试", "summary": "教学例子中，主食和配菜分开显示。",
    "scope": "测试资料", "keywords": ["主食", "配菜"],
    "source": {"url": "https://example.invalid/teaching"},
    "verification_status": "online_verified", "human_review_status": "approved",
}


class KnowledgeTests(unittest.TestCase):
    def test_bm25_excludes_pending_and_ranks_chinese(self):
        pending = {**SNIPPET, "id": "KB-PENDING", "human_review_status": "pending"}
        unrelated = {**SNIPPET, "id": "KB-OTHER", "title": "图书借阅",
                     "summary": "借阅请到图书馆。", "keywords": ["图书"]}
        with TemporaryDirectory() as path:
            filename = Path(path) / "corpus.json"
            filename.write_text(json.dumps({"snippets": [pending, unrelated, SNIPPET]}), encoding="utf-8")
            approved = load_approved(filename)
        self.assertEqual({row["id"] for row in approved}, {"KB-OTHER", "KB-TEST-FOOD"})
        self.assertEqual([row["id"] for row in retrieve("主食和配菜", approved)], ["KB-TEST-FOOD"])

    def test_knowledge_needs_reviewed_corpus_and_rejects_off_topic(self):
        with patch("agents.rag.ModelClient") as model:
            self.assertTrue(answer("主食如何搭配", corpus=[])["abstained"])
            self.assertTrue(answer("食物过敏怎么治", corpus=[SNIPPET])["abstained"])
            model.assert_not_called()

    def test_citations_must_be_retrieved_and_linked_to_original(self):
        client = unittest.mock.Mock(ready=True, runtime_mode="rule")
        client.complete.return_value = {"answer": "主食和配菜分开显示。", "citations": ["NOT-RETRIEVED"],
                                        "abstained": False}
        self.assertTrue(answer("主食和配菜", corpus=[SNIPPET], client=client)["abstained"])
        client.complete.return_value["citations"] = ["KB-TEST-FOOD"]
        result = answer("主食和配菜", corpus=[SNIPPET], client=client)
        self.assertFalse(result["abstained"])
        self.assertEqual(result["sources"][0]["url"], SNIPPET["source"]["url"])
        self.assertEqual(result["sources"][0]["source_id"], "SRC-TEST")


class VisionTests(unittest.TestCase):
    def test_preview_requires_image_and_keeps_unknown_fields(self):
        with patch("agents.vision.ModelClient") as client:
            with self.assertRaises(ValueError):
                preview(b"not an image", "image/png")
            client.assert_not_called()
            client.return_value.complete.return_value = {"rows": [{"name": "示例餐", "price_text": "8元/份"}]}
            with patch.dict("os.environ", {"VISION_MODEL_ID": "vision-fixture"}):
                png = b"\x89PNG\r\n\x1a\n" + b"mock image contents"
                row = preview(png, "image/png")["rows"][0]
            self.assertIsNone(row["unit"])
            self.assertIsNone(row["spec"])
            self.assertIsNone(row["window"])
            self.assertEqual(row["price_text"], "8元/份")
            self.assertEqual(client.call_args.args[0]["TEXT_MODEL_ID"], "vision-fixture")
            self.assertEqual(client.return_value.complete.call_args.kwargs["image"], ("image/png", png))

    def test_model_sends_inline_image_and_does_not_read_provider_error_body(self):
        env = {"NUTRICAMPUS_ENABLE_LIVE": "1", "MODEL_PROVIDER": "deepseek",
               "TEXT_MODEL_ID": "vision-fixture", "MODEL_API_KEY": "test-only",
               "MODEL_BASE_URL": "https://api.deepseek.com"}

        def fake(req, timeout):
            messages = json.loads(req.data)["messages"]
            image = messages[-1]["content"][1]["image_url"]["url"]
            self.assertEqual(image, "data:image/png;base64,YWJj")
            raise HTTPError(req.full_url, 429, "test-only", None, None)

        client = ModelClient(env, fake)
        with self.assertRaisesRegex(ModelError, "错误状态"):
            client.complete("return JSON", {}, image=("image/png", b"abc"))
        self.assertEqual(client.records[0]["http_status"], 429)
        self.assertEqual(client.records[0]["mode"], "mock")


class ExperimentAdaptersTests(unittest.TestCase):
    def test_rules_and_llm_use_same_conditions_and_slot_values(self):
        case = {"text": "预算15元，在二食堂吃，不吃鸡蛋。", "payload": {"budget_fen": 2500}}
        expected = {"budget_fen": 1500, "canteen": "二食堂", "prefs": ["noEgg"], "excluded_ids": []}
        self.assertEqual(intent_rules(case)["intent"], expected)
        with patch("agents.experiments._client") as get_client:
            get_client.return_value.records = [{"input_tokens": 18, "output_tokens": 7}]
            get_client.return_value.complete.return_value = {
                "updates": {"budget_fen": 1500, "canteen": "二食堂"}, "add_prefs": ["noEgg"]}
            result = intent_llm(case)
        self.assertEqual(result["intent"], expected)
        self.assertEqual(result["usage"], {"calls": 1, "input_tokens": 18, "output_tokens": 7})

    def test_single_llm_keeps_proposed_price_for_independent_scorer(self):
        with patch("agents.experiments._client") as get_client:
            client = get_client.return_value
            client.records = []
            client.complete.return_value = {"status": "ok", "plans": [{"ids": ["b3"], "price_fen": 12}]}
            result = workflow_single_llm({"text": "配一餐"})
            client.complete.assert_called_once()
        self.assertEqual(result["plans"], [{"ids": ["b3"], "price_fen": 12}])
