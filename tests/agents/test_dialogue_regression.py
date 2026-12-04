"""Regressions for clear requests wrongly interrupted by the model."""
from copy import deepcopy
import unittest

from agents.model import ModelError
from agents.workflow import SUPERVISOR_PROMPT, execute
from services.api.core import plan


def dish(id_, name, category, price, *, egg=False):
    return {
        "id": id_, "name": name, "category": category, "price_fen": price,
        "canteen": "养贤府", "window": "测试档口", "available": True,
        "spicy": False, "meat": False, "egg": egg, "mushroom": False,
        "origin": "demo", "source": "test-only",
    }


DISHES = [
    dish("staple", "玉米刀切", "主食", 100),
    dish("other-staple", "米饭", "主食", 80),
    dish("first", "麻辣豆腐", "配菜", 200),
    dish("second", "青菜豆腐", "配菜", 200),
    dish("third", "番茄烧豆腐", "配菜", 250),
    dish("veg", "素白菜", "蔬菜", 100),
]
PAYLOAD = {
    "budget_fen": 1500, "canteen": "养贤府", "taste": "mild", "prefs": [],
    "previous_ids": ["staple", "first", "veg"], "excluded_ids": [],
}


class FalseClarification:
    ready = True
    runtime_mode = "rule"

    def __init__(self, *, review_failed=False):
        self.review_failed = review_failed

    def complete(self, prompt, context):
        if prompt == SUPERVISOR_PROMPT:
            return {"needs_clarification": True, "question": "没有完整菜单，请进一步确认。"}
        if self.review_failed:
            raise ModelError("fixture review timeout")
        return {"reasons": ["主食配菜和蔬菜的搭配可提供多样选择。"] * len(context["plans"])}


class DialogueRegression(unittest.TestCase):
    def execute(self, text, *, payload=None, dishes=None, client=None, solver=None):
        calls = []

        def traced(conditions, rows, *, required_ids=()):
            calls.append({**deepcopy(conditions), "new_required_ids": required_ids})
            inherited = conditions.get("recommendation_context", {}).get("required_ids", [])
            return (solver or plan)(conditions, rows, required_ids=[*inherited, *required_ids])

        result = execute({**(PAYLOAD if payload is None else payload), "text": text}, traced,
                         lambda: DISHES if dishes is None else dishes, client or FalseClarification())
        return result, calls

    def test_two_named_swaps_keep_staple_budget_and_exclusions(self):
        current = deepcopy(PAYLOAD)
        first, seen = self.execute("保留玉米刀切，把麻辣豆腐换成另一道配菜。", payload=current)
        self.assertEqual(first["status"], "ok")
        self.assertEqual(seen[0]["excluded_ids"], ["first"])
        self.assertEqual(seen[0]["previous_ids"], current["previous_ids"])
        self.assertEqual(seen[0]["new_required_ids"], ["staple"])
        top = first["plans"][0]
        self.assertIn("staple", top["ids"])
        self.assertNotIn("first", top["ids"])
        self.assertIn("second", top["ids"])
        following = {**current, "previous_ids": top["ids"], "excluded_ids": ["first"], "budget_fen": 500,
                     "prefs": ["noMeat"]}
        second, seen = self.execute("保留主食，换掉青菜豆腐，也不要上一轮换掉的麻辣豆腐。", payload=following)
        self.assertEqual(second["status"], "ok")
        self.assertEqual(seen[0]["budget_fen"], 500)
        self.assertEqual(seen[0]["prefs"], ["noMeat"])
        self.assertEqual(seen[0]["excluded_ids"], ["first", "second"])
        for candidate in second["plans"]:
            self.assertIn("staple", candidate["ids"])
            self.assertIn("third", candidate["ids"])
            self.assertLessEqual(candidate["price_fen"], 500)
        self.assertEqual(following["excluded_ids"], ["first"])

    def test_budget_reduction_reaches_solver_without_menu_in_model_reply(self):
        for text in (
            "预算再缩紧到五元，还是在养贤府，帮我重新搭一份。",
            "把已确认的15元预算降低为5元。食堂仍然是养贤府，其他条件不变，请重新推荐一份餐盘。",
            "预算降到5元，保留玉米刀切，把麻辣豆腐换成另一道配菜。",
        ):
            with self.subTest(text=text):
                result, calls = self.execute(text)
                self.assertEqual(result["status"], "ok")
                self.assertEqual(calls[0]["budget_fen"], 500)
                self.assertTrue(all(p["price_fen"] <= 500 for p in result["plans"]))

    def test_added_egg_exclusion_does_not_accept_unknown_ingredients(self):
        rows = [{**d, "egg": None if d["category"] == "配菜" else d["egg"]} for d in DISHES]
        result, calls = self.execute("这份不要鸡蛋。", dishes=rows)
        self.assertEqual(result["status"], "infeasible")
        self.assertEqual(result["plans"], [])
        self.assertIn("noEgg", calls[0]["prefs"])

    def test_budget_increase_ambiguity_and_unsupported_conditions_still_clarify(self):
        for text in ("把预算提高到25元。", "换一道菜。", "预算改成5元，还要恰好30克蛋白质。",
                     "保留玉米刀切，换掉玉米刀切。", "预算5元，预算10元。"):
            with self.subTest(text=text):
                result, calls = self.execute(text)
                self.assertEqual(result["status"], "needs_clarification")
                self.assertEqual(result["plans"], [])
                self.assertEqual(calls, [])

    def test_duplicate_named_swap_target_stays_ambiguous(self):
        class GuessesTarget(FalseClarification):
            def complete(self, prompt, context):
                if prompt == SUPERVISOR_PROMPT:
                    return {"exclude_ids": ["first"]}
                return super().complete(prompt, context)

        duplicate = dish("duplicate", "麻辣豆腐", "配菜", 180)
        payload = {**PAYLOAD, "previous_ids": ["staple"]}
        result, calls = self.execute("把麻辣豆腐换成另一道配菜。", payload=payload,
                                     dishes=[*DISHES, duplicate], client=GuessesTarget())
        self.assertEqual(result["status"], "needs_clarification")
        self.assertEqual(calls, [])

    def test_cannot_drop_kept_staple_even_when_a_candidate_passes_other_checks(self):
        def without_staple(conditions, dishes, *, required_ids):
            override = {**conditions, "previous_ids": [], "excluded_ids": [*conditions["excluded_ids"], "staple"]}
            return plan(override, dishes)
        result, calls = self.execute("保留玉米刀切，把麻辣豆腐换成另一道配菜。", solver=without_staple)
        self.assertTrue(calls)
        self.assertEqual(result["plans"], [])
        self.assertEqual(result["status"], "degraded")

    def test_inherited_lock_survives_new_swap_and_budget(self):
        payload = {**PAYLOAD, "excluded_ids": ["first"], "prefs": ["noEgg"],
                   "previous_ids": ["staple", "second", "veg"],
                   "recommendation_context": {"required_ids": ["staple"]}}
        result, calls = self.execute("预算降到五元，换掉青菜豆腐。", payload=payload)
        self.assertEqual(result["status"], "ok")
        self.assertFalse(calls[0]["new_required_ids"])
        self.assertEqual(calls[0]["prefs"], ["noEgg"])
        for candidate in result["plans"]:
            self.assertIn("staple", candidate["ids"])
            self.assertFalse({"first", "second"}.intersection(candidate["ids"]))
            self.assertLessEqual(candidate["price_fen"], 500)
        result, calls = self.execute("换掉玉米刀切。", payload=payload)
        self.assertEqual((result["status"], calls), ("needs_clarification", []))

    def test_swap_slot_resolves_from_current_plate(self):
        result, calls = self.execute("保留主食，换一道配菜。")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(calls[0]["new_required_ids"], ["staple"])
        self.assertEqual(calls[0]["excluded_ids"], ["first"])

    def test_timeout_keeps_only_validated_incumbent(self):
        def timeout(conditions, dishes, *, required_ids):
            result = plan(conditions, dishes, required_ids=required_ids)
            return {**result, "status": "degraded", "termination": "feasible_timeout"}

        result, _ = self.execute("保留主食，换掉麻辣豆腐。", solver=timeout)
        self.assertEqual((result["status"], result["mode"], result["termination"]),
                         ("degraded", "rule", "feasible_timeout"))
        self.assertTrue(result["plans"])
        self.assertTrue(all("staple" in p["ids"] and "first" not in p["ids"] for p in result["plans"]))

    def test_review_timeout_never_claims_live_success(self):
        result, calls = self.execute("预算降到五元。", client=FalseClarification(review_failed=True))
        self.assertTrue(calls)
        self.assertEqual((result["status"], result["mode"]), ("degraded", "rule"))
        self.assertTrue(any(e["node"] == "Review" and e["status"] == "failed" for e in result["events"]))
