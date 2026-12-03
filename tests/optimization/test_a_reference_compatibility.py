"""Read-only compatibility checks for A's optional, not-yet-merged reference module.

Skipped on main until A's module lands; executable in an A worktree with only
the C module/tests overlaid. The raised gate is a labelled test override.
"""
import importlib.util
import unittest
from unittest.mock import patch

from services.api.integrations import Integrations
from services.api.optimization import MAX_DISHES, solve, validate_plan

HAS_REFERENCE = importlib.util.find_spec("services.api.campus_menu") is not None


def reference_rows():
    return [{"id": f"reference-double-{i}", "name": "完整面食套餐测试项",
             "canteen": "养贤府" if i % 2 else "家和堂", "window": "合成测试档口",
             "category": "套餐", "price_fen": 1000+i % 5, "available": True,
             "spicy": None, "meat": None, "egg": None, "mushroom": None,
             "origin": "collected", "source": "synthetic-test-only-not-campus-data",
             "reference_eligible": True, "review_state": "needs_review",
             "supply_status": "unknown", "price_unit": "套"} for i in range(1479)]


@unittest.skipUnless(HAS_REFERENCE, "A campus_reference module is not merged in this main baseline")
class AReferenceCompatibilityTests(unittest.TestCase):
    def test_existing_a_gate_is_a_separate_integration_limit(self):
        from services.api import campus_menu
        if campus_menu.C_OPTIMIZER_MAX_DISHES != 500:
            self.skipTest("A has already changed its original 500-row gate")
        result = Integrations(solver=solve, validator=validate_plan).plan({}, reference_rows())
        self.assertEqual(result["status"], "ok")
        self.assertTrue(any(event["node"] == "optimizer" and event["status"] == "skipped"
                            for event in result["events"]))

    def test_proposed_gate_change_allows_real_c_solver_without_a_file_edit(self):
        from services.api import campus_menu
        with patch.object(campus_menu, "C_OPTIMIZER_MAX_DISHES", MAX_DISHES):
            result = Integrations(solver=solve, validator=validate_plan).plan({}, reference_rows())
        self.assertEqual(result["status"], "ok")
        self.assertTrue(any(event["node"] == "solve" and event["detail"].startswith("cp_sat:")
                            for event in result["events"]))
        self.assertFalse(any(event["node"] == "optimizer" for event in result["events"]))
        for plan in result["plans"]:
            self.assertEqual(plan["nutrition"]["method"], "unknown")
            self.assertEqual(plan["price_fen"], sum(d["price_fen"] for d in plan["items"]))
            self.assertTrue(all(d["supply_status"] == "unknown" for d in plan["items"]))

    def test_unknown_ingredients_still_prevent_explicit_exclusion(self):
        from services.api import campus_menu
        rows = reference_rows()
        with patch.object(campus_menu, "C_OPTIMIZER_MAX_DISHES", MAX_DISHES):
            result = Integrations(solver=solve, validator=validate_plan).plan({"prefs": ["noEgg"]}, rows)
        self.assertEqual(result["status"], "infeasible")
        self.assertEqual(result["plans"], [])
        public = campus_menu.public_dish(rows[0])
        self.assertIsNone(public["available"])
        with self.assertRaises(ValueError):
            validate_plan([public["id"]], {}, [public])


if __name__ == "__main__":
    unittest.main()
