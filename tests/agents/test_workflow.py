"""All model outputs here are explicitly test doubles; no external API requests."""
from copy import deepcopy
import json
import os
import unittest
from unittest.mock import patch
from services.api import core
from services.api.integrations import checked_result, Integrations
from agents import run
from agents.workflow import execute
from agents.model import ModelClient, ModelError


ROWS = [{"id": "combo", "name": "示例套餐", "canteen": "二食堂", "window": "示例窗口",
    "category": "套餐", "price_fen": 1200, "available": True, "spicy": False,
    "meat": False, "egg": False, "mushroom": False, "origin": "collected", "source": "test-only"}]
PAYLOAD = {"budget_fen": 2000, "canteen": "", "taste": "all", "goal": "balanced",
    "prefs": [], "excluded_ids": [], "previous_ids": ["combo"], "text": "不吃辣，在二食堂吃"}
INTENT = {"updates": {"canteen": "二食堂", "taste": "mild"}, "add_prefs": [], "exclude_ids": []}


class FakeClient:
    ready = True
    runtime_mode = "rule"  # A test double must not claim a live product response.
    def __init__(self, intent=None, review=None, fail_at=None):
        self.intent = deepcopy(INTENT if intent is None else intent)
        self.review = {"reasons": ["主食、配菜和蔬菜可共同构成多样用餐选择，份量与配方需向窗口确认。"]} if review is None else review
        self.calls = 0
        self.fail_at = fail_at
    def complete(self, system, data):
        self.calls += 1
        if self.calls == self.fail_at:
            raise ModelError("test-only timeout")
        return self.intent if self.calls == 1 else self.review


class WorkflowTests(unittest.TestCase):
    def execute(self, client=None, payload=None, rows=None, solve=None):
        return execute(deepcopy(PAYLOAD if payload is None else payload),
            solve or core.plan, lambda: deepcopy(ROWS if rows is None else rows), client or FakeClient())

    def test_closed_loop_and_outer_contract(self):
        result = self.execute()
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["mode"], "rule")
        self.assertEqual(result["plans"][0]["price_fen"], 1200)
        self.assertEqual(checked_result(result, PAYLOAD, ROWS, agent=True)["status"], "ok")
        self.assertEqual([e["node"] for e in result["events"] if e["status"] == "started"],
                         ["menu", "Supervisor", "Planning", "Review"])
        self.assertTrue(all(set(e) == {"node", "status", "detail"} for e in result["events"]))

    def test_no_configuration_never_calls_tools_or_provider(self):
        with patch.dict(os.environ, {}, clear=True):
            result = run(PAYLOAD, lambda *_: self.fail("solver called"), lambda: self.fail("menu called"))
        self.assertEqual(result["status"], "degraded")
        self.assertEqual(result["plans"], [])

    def test_missing_text(self):
        with self.assertRaises(ValueError):
            self.execute(payload={})

    def test_ambiguity(self):
        client = FakeClient(intent={"needs_clarification": True, "question": "要换掉哪道菜？"})
        result = self.execute(client, solve=lambda *_: self.fail("solver called"))
        self.assertEqual(result["status"], "needs_clarification")
        self.assertEqual(client.calls, 1)

    def test_keep_previous_and_confirmed_exclusions(self):
        p = deepcopy(PAYLOAD)
        p.update(prefs=["noEgg"], excluded_ids=["old"])
        def solver(effective, rows, *, required_ids=()):
            self.assertEqual(effective["previous_ids"], ["combo"])
            self.assertFalse(required_ids)
            self.assertEqual(effective["prefs"], ["noEgg"])
            self.assertEqual(effective["excluded_ids"], ["old"])
            return core.plan(effective, rows)
        self.assertEqual(self.execute(payload=p, solve=solver)["status"], "ok")

    def test_relaxations_require_form_confirmation(self):
        for updates, original in [({"budget_fen": 3000}, {}), ({"canteen": "二食堂"}, {"canteen": "一食堂"}),
                                  ({"taste": "all"}, {"taste": "mild"})]:
            with self.subTest(updates=updates):
                p = {**deepcopy(PAYLOAD), **original}
                r = self.execute(FakeClient(intent={"updates": updates}), payload=p)
                self.assertEqual(r["status"], "needs_clarification")

    def test_invalid_intents(self):
        for intent in [{"price_fen": 1}, {"updates": {"budget_fen": True}}, {"exclude_ids": ["imaginary"]},
                       {"needs_clarification": "false"}, {"add_prefs": ["skipMeal"]}]:
            with self.subTest(intent=intent):
                self.assertEqual(self.execute(FakeClient(intent=intent))["status"], "degraded")

    def test_no_solution_and_no_review_call(self):
        client = FakeClient(intent={"exclude_ids": ["combo"]})
        r = self.execute(client)
        self.assertEqual(r["status"], "infeasible")
        self.assertEqual(client.calls, 1)

    def test_unknown_ingredients_cannot_satisfy_exclusion(self):
        rows = deepcopy(ROWS)
        rows[0]["egg"] = None
        r = self.execute(FakeClient(intent={"add_prefs": ["noEgg"]}), rows=rows)
        self.assertEqual(r["status"], "infeasible")

    def test_solver_failure(self):
        def broken(*_, **kwargs):
            raise RuntimeError("test-only failure")
        self.assertEqual(self.execute(solve=broken)["status"], "degraded")

    def test_menu_failure(self):
        def broken():
            raise OSError("test-only failure")
        self.assertEqual(execute(PAYLOAD, core.plan, broken, FakeClient())["status"], "degraded")

    def test_fabricated_dish_and_price_are_rejected(self):
        for field, value in [("ids", ["imaginary"]), ("price_fen", 1)]:
            with self.subTest(field=field):
                def solver(p, rows, **kwargs):
                    r = core.plan(p, rows)
                    r["plans"][0][field] = value
                    return r
                client = FakeClient(fail_at=2)
                result = self.execute(client, solve=solver)
                self.assertEqual((result["status"], result["plans"], client.calls), ("degraded", [], 1))

    def test_timeouts_at_both_model_nodes(self):
        result = self.execute(FakeClient(fail_at=1))
        self.assertEqual((result["status"], result["plans"]), ("degraded", []))
        self.assert_review_fallback(self.execute(FakeClient(fail_at=2)))

    def test_unexpected_review_exception_preserves_validated_plans(self):
        for error in (TimeoutError("test-only timeout"), RuntimeError("test-only failure")):
            with self.subTest(error=type(error).__name__):
                client = FakeClient()
                with patch.object(client, "complete", side_effect=[INTENT, error]):
                    self.assert_review_fallback(self.execute(client))

    def test_review_structure(self):
        for review in [[], {}, {"reasons": []}, {"reasons": [1]}, {"reasons": ["x", "y"]}]:
            with self.subTest(review=review):
                self.assert_review_fallback(self.execute(FakeClient(review=review)))

    def test_review_receives_categories_without_unneeded_meal_numbers(self):
        client = FakeClient()
        with patch.object(client, "complete", wraps=client.complete) as complete:
            self.assertEqual(self.execute(client)["status"], "ok")
        context = complete.call_args_list[1].args[1]
        self.assertEqual(context, {"goal": "balanced", "plans": [
            {"categories": ["套餐"], "nutrition_method": "unknown"},
        ]})

    def test_rejected_live_review_exposes_rule_degradation(self):
        client = FakeClient(review={"reasons": ["含蛋白质30克"]})
        client.runtime_mode = "live_model"  # Simulate the mode flag without sending a request.
        result = self.execute(client)
        self.assert_review_fallback(result)

    def assert_review_fallback(self, result):
        self.assertEqual((result["status"], result["mode"]), ("degraded", "rule"))
        self.assertNotIn("termination", result)
        self.assertEqual([(p["ids"], p["price_fen"]) for p in result["plans"]], [(["combo"], 1200)])
        self.assertIn("已按本轮确认条件复核", result["plans"][0]["reason"])
        self.assertTrue(any(e["node"] == "Planning" and e["status"] == "completed" for e in result["events"]))
        self.assertTrue(any(e["node"] == "Review" and e["status"] == "failed" for e in result["events"]))

    def test_review_allows_character_in_non_numeric_context(self):
        result = self.execute(FakeClient(review={"reasons": ["多元的食物搭配可支持规律用餐。"]}))
        self.assertEqual(result["status"], "ok")

    def test_unsupported_numeric_or_link_claims(self):
        for reason in ("只要一元", "含蛋白质30克", "来源https://invented.invalid", "按目标体重控制进食"):
            with self.subTest(reason=reason):
                self.assert_review_fallback(self.execute(FakeClient(review={"reasons": [reason]})))

    def test_unexpected_tool_exception_is_safe(self):
        def broken(*_, **kwargs):
            raise LookupError("test-only error")
        self.assertEqual(self.execute(solve=broken)["status"], "degraded")

    def test_input_snapshot_not_mutated(self):
        p, rows = deepcopy(PAYLOAD), deepcopy(ROWS)
        execute(p, core.plan, lambda: rows, FakeClient())
        self.assertEqual(p, PAYLOAD)
        self.assertEqual(rows, ROWS)

    def test_existing_A_adapter(self):
        def agent(p, solve, menu):
            return execute(p, solve, menu, FakeClient())
        result = Integrations(agent=agent, live=True).chat(PAYLOAD, ROWS, True)
        self.assertEqual(result["status"], "ok")


class ModelAdapterTests(unittest.TestCase):
    def env(self):
        return {"MODEL_BASE_URL": "https://model.invalid/v1", "TEXT_MODEL_ID": "test-model",
                "MODEL_API_KEY": "not-a-real-credential", "NUTRICAMPUS_ENABLE_LIVE": "1"}

    def test_live_disabled_gate(self):
        env = self.env(); env["NUTRICAMPUS_ENABLE_LIVE"] = "0"
        c = ModelClient(env, transport=lambda *_: self.fail("network called"))
        with self.assertRaises(ModelError):
            c.complete("prompt", {})
        self.assertEqual(c.records, [])

    def test_https_validation(self):
        for url in ("http://model.invalid/v1", "https://user:pass@model.invalid/v1", "https://model.invalid/v1?key=x"):
            with self.subTest(url=url):
                env = self.env(); env["MODEL_BASE_URL"] = url
                with self.assertRaises(ModelError):
                    ModelClient(env, transport=lambda *_: self.fail("network called")).complete("prompt", {})

    def test_json_usage_and_redacted_metadata(self):
        def fake(req, timeout):
            self.assertEqual(req.full_url, "https://model.invalid/v1/chat/completions")
            self.assertEqual(json.loads(req.data)["response_format"], {"type": "json_object"})
            return json.dumps({"choices": [{"message": {"content": '{"ok":true}'}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 7}}).encode()
        client = ModelClient(self.env(), fake)
        self.assertEqual(client.complete("PRIVATE TEST PROMPT", {}), {"ok": True})
        record = client.records[0]
        self.assertEqual(record["mode"], "mock")
        self.assertEqual(record["input_tokens"], 11)
        self.assertIsNone(record["cost"])
        self.assertNotIn("not-a-real-credential", json.dumps(record))
        self.assertNotIn("PRIVATE TEST PROMPT", json.dumps(record))

    def test_official_deepseek_json_requests_disable_thinking(self):
        env = {**self.env(), "MODEL_PROVIDER": "deepseek", "MODEL_BASE_URL": "https://api.deepseek.com"}
        def fake(req, timeout):
            body = json.loads(req.data)
            self.assertEqual(body["thinking"], {"type": "disabled"})
            self.assertEqual(body["response_format"], {"type": "json_object"})
            return json.dumps({"choices": [{"message": {"content": "{}"}}]}).encode()
        self.assertEqual(ModelClient(env, fake).complete("return JSON", {}), {})

    def test_bad_json_and_timeout_metadata(self):
        def timeout(*_):
            raise TimeoutError("sensitive test-only error")
        for transport in (lambda *_: b"bad-json", timeout, lambda *_: b"{}", lambda *_: b"x" * 1_048_577):
            with self.subTest(transport=transport):
                c = ModelClient(self.env(), transport)
                with self.assertRaises(ModelError):
                    c.complete("prompt", {})
                self.assertEqual(c.records[0]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
