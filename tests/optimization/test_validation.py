"""TASK-010 independent constraint verification and strict input regression."""
from copy import deepcopy
import unittest

from services.api.optimization.validation import conditions, validate_dishes, validate_plan


def dish(identifier="combo", category="套餐", **updates):
    result = {
        "id": identifier, "name": "测试菜", "canteen": "一食堂", "window": "测试窗口",
        "category": category, "price_fen": 500, "available": True,
        "spicy": False, "meat": False, "egg": False, "mushroom": False,
        "origin": "demo", "source": "synthetic-test-only",
    }
    result.update(updates)
    return result


class ConditionsTests(unittest.TestCase):
    def test_defaults_and_normalization(self):
        self.assertEqual(conditions({}), {
            "budget": 2000, "canteen": "", "taste": "all", "goal": "balanced",
            "tags": [], "excluded": set(), "previous": set(),
        })
        payload = {"prefs": ["noMushroom", "noEgg", "noEgg"],
                   "excluded_ids": ["x", "x"], "previous_ids": ["y"]}
        before = deepcopy(payload)
        normalized = conditions(payload)
        self.assertEqual(normalized["tags"], ["egg", "mushroom"])
        self.assertEqual(normalized["excluded"], {"x"})
        self.assertEqual(payload, before)

    def test_invalid_conditions_raise_value_error(self):
        invalid = [None, [], "request", {"budget_fen": True}, {"budget_fen": 1.0},
                   {"budget_fen": 0}, {"budget_fen": 100001}, {"budget_fen": "2000"},
                   {"canteen": None}, {"canteen": "x" * 101}, {"taste": []},
                   {"taste": {}}, {"taste": "hot"}, {"goal": []}, {"goal": {}},
                   {"goal": "diet"}, {"prefs": "noEgg"}, {"prefs": [None]},
                   {"prefs": ["unknown"]}, {"excluded_ids": [["x"]]},
                   {"previous_ids": [""]}, {"excluded_ids": ["x"] * 501},
                   {"previous_ids": ["x" * 101]}, {"text": None}, {"text": "x" * 501}]
        for payload in invalid:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                conditions(payload)

    def test_boundary_conditions(self):
        self.assertEqual(conditions({"budget_fen": 1})["budget"], 1)
        self.assertEqual(conditions({"budget_fen": 100000, "text": "x" * 500})["budget"], 100000)


class MenuTests(unittest.TestCase):
    def test_menu_copy_and_empty_menu(self):
        original = [dish(extra={"a": [1]})]
        copied = validate_dishes(original)
        copied[0]["extra"]["a"].append(2)
        self.assertEqual(original[0]["extra"], {"a": [1]})
        self.assertEqual(validate_dishes([]), [])

    def test_invalid_menu_and_required_fields(self):
        invalid = [None, {}, [None], [dish(), dish()], [dish()] * 501]
        for field in dish():
            row = dish()
            del row[field]
            invalid.append([row])
        for field, value in [
            ("price_fen", True), ("price_fen", 1.5), ("price_fen", 0),
            ("price_fen", 100000001), ("available", 1), ("available", None),
            ("spicy", 0), ("meat", "false"), ("egg", []), ("mushroom", {}),
            ("id", []), ("id", " "), ("id", "x" * 101), ("canteen", "x" * 101),
            ("name", None), ("window", 9), ("category", "汤"), ("origin", "real"),
            ("source", None),
        ]:
            invalid.append([dish(**{field: value})])
        for rows in invalid:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                validate_dishes(rows)

    def test_nullable_tags_and_expensive_facts(self):
        rows = [dish(price_fen=100000000, spicy=None, meat=None, egg=None, mushroom=None)]
        self.assertEqual(validate_dishes(rows), rows)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dish("rice", "主食", price_fen=200),
                     dish("side", "配菜", price_fen=600),
                     dish("veg", "蔬菜", price_fen=300), dish()]

    def test_valid_complete_meals_and_exact_budget(self):
        self.assertEqual(validate_plan(["rice", "side", "veg"], {"budget_fen": 1100}, self.rows),
                         {"pass": True, "violations": [], "price_fen": 1100})
        self.assertTrue(validate_plan(["combo"], {}, self.rows)["pass"])
        self.assertTrue(validate_plan(("combo",), {}, self.rows)["pass"])

    def test_canteen_and_legacy_unrestricted_aliases(self):
        for canteen in ("", "all", "所有食堂", "一食堂"):
            self.assertTrue(validate_plan(["combo"], {"canteen": canteen}, self.rows)["pass"])
        self.assertIn("食堂范围不符", validate_plan(["combo"], {"canteen": "二食堂"}, self.rows)["violations"])
        self.rows[2]["canteen"] = "二食堂"
        self.assertIn("食堂范围不符", validate_plan(["rice", "side", "veg"], {}, self.rows)["violations"])

    def test_empty_unknown_and_malformed_ids_fail(self):
        for ids in (None, {}, "combo", [], ["missing"], ["rice", "missing"], [["combo"]], [None]):
            with self.subTest(ids=ids):
                result = validate_plan(ids, {}, self.rows)
                self.assertFalse(result["pass"])
                self.assertEqual(result["price_fen"], 0)

    def test_structure_and_duplicates(self):
        for ids in (["rice"], ["rice", "side"], ["combo", "veg"], ["combo", "combo"],
                    ["rice", "side", "veg", "combo"]):
            self.assertIn("餐盘类别不完整", validate_plan(ids, {}, self.rows)["violations"])
        self.assertIn("重复菜品", validate_plan(["combo", "combo"], {}, self.rows)["violations"])

    def test_supplied_price_recomputed_and_budget_checked(self):
        self.rows[3]["price_fen"] = 501
        result = validate_plan(["combo"], {"budget_fen": 500}, self.rows)
        self.assertEqual(result["price_fen"], 501)
        self.assertIn("超预算", result["violations"])

    def test_sold_out_and_excluded(self):
        self.rows[3]["available"] = False
        result = validate_plan(["combo"], {"excluded_ids": ["combo"]}, self.rows)
        self.assertIn("菜品供应未确认", result["violations"])
        self.assertIn("包含已排除菜品", result["violations"])

    def test_explicit_exclusion_rejects_unknown_and_true(self):
        for pref, tag in (("noEgg", "egg"), ("noMeat", "meat"), ("noMushroom", "mushroom")):
            for value in (None, True):
                self.rows[3][tag] = value
                with self.subTest(pref=pref, value=value):
                    result = validate_plan(["combo"], {"prefs": [pref]}, self.rows)
                    self.assertIn("配料存在或信息未知", result["violations"])
            self.rows[3][tag] = False
            self.assertTrue(validate_plan(["combo"], {"prefs": [pref]}, self.rows)["pass"])

    def test_taste_requires_confirmed_information(self):
        for value in (None, True):
            self.rows[3]["spicy"] = value
            self.assertIn("不满足不辣要求", validate_plan(["combo"], {"taste": "mild"}, self.rows)["violations"])
        for value in (None, False):
            self.rows[3]["spicy"] = value
            self.assertIn("缺少已确认辣菜", validate_plan(["combo"], {"taste": "spicy"}, self.rows)["violations"])
        self.rows[1]["spicy"] = True
        self.assertTrue(validate_plan(["rice", "side", "veg"], {"taste": "spicy"}, self.rows)["pass"])

    def test_previous_never_overrides_constraints(self):
        self.assertFalse(validate_plan(["combo"], {
            "previous_ids": ["combo"], "excluded_ids": ["combo"],
        }, self.rows)["pass"])

    def test_independent_of_solver_imports_and_filters(self):
        # Validation uses the original supplied snapshot, including banned rows.
        self.rows[0]["egg"] = None
        result = validate_plan(["rice", "side", "veg"], {"prefs": ["noEgg"]}, self.rows)
        self.assertFalse(result["pass"])
        self.assertIn("配料存在或信息未知", result["violations"])


if __name__ == "__main__":
    unittest.main()
