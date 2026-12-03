"""C's tool contract with the merged B workflow; all model responses are doubles."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import unittest

from agents.workflow import execute
from services.api import core
from services.api.optimization import solve, warmup


class ModelDouble:
    ready = True
    runtime_mode = "rule"

    def __init__(self, excluded):
        self.excluded = excluded
        self.calls = 0

    def complete(self, prompt, payload):
        self.calls += 1
        if "Supervisor v1" in prompt:
            return {"updates": {}, "add_prefs": [], "exclude_ids": self.excluded,
                    "needs_clarification": False}
        return {"reasons": ["保留已确认条件，配方营养仍以来源说明为准。"] * len(payload["plans"])}


class AgentToolIntegrationTests(unittest.TestCase):
    def test_task006_cli_settings_only_register_supported_external_cp_adapter(self):
        from reports.experiments.run import load_adapters
        config = json.loads(Path("services/api/optimization/phase2-evaluation-settings.json").read_text())
        spec = "optimization:cp_sat=services.api.optimization.scale_experiments:cp_sat_evaluate"
        loaded = load_adapters([spec], config)
        self.assertEqual(set(loaded), {"optimization:cp_sat"})
        self.assertTrue(callable(loaded["optimization:cp_sat"]))
        # A's CLI reserves enumeration for its own baseline; the C phase2 fair
        # scale comparison does not pretend that CLI overrides it.
        with self.assertRaises(ValueError):
            load_adapters(["optimization:enumeration=services.api.optimization.scale_experiments:enum_evaluate"], config)

    def test_b_calls_c_for_two_successive_swaps_and_keeps_constraints(self):
        rows = list(core._demo_rows())
        payload = {"budget_fen": 2000, "canteen": "一食堂", "prefs": ["noMushroom"]}
        initial = solve(payload, rows)
        self.assertEqual(initial["status"], "ok")
        prior = initial["plans"][0]["ids"]
        exclusions = set()
        for turn in range(2):
            target = prior[turn % len(prior)]
            request = dict(payload, text="换掉指定菜，其余尽量保留", previous_ids=prior,
                           excluded_ids=sorted(exclusions))
            client = ModelDouble([target])
            calls = []

            def tool(conditions, dishes):
                calls.append(deepcopy(conditions))
                return solve(conditions, dishes)

            result = execute(request, tool, lambda: deepcopy(rows), client)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(client.calls, 2)  # Local doubles only; no provider request.
            self.assertEqual(len(calls), 1)
            exclusions.add(target)
            self.assertEqual(set(calls[0]["excluded_ids"]), exclusions)
            self.assertEqual(calls[0]["budget_fen"], 2000)
            self.assertEqual(calls[0]["prefs"], ["noMushroom"])
            self.assertEqual(set(calls[0]["previous_ids"]), set(prior))
            for plan in result["plans"]:
                self.assertTrue(core.validate_plan(plan["ids"], calls[0], rows)["pass"])
                self.assertFalse(exclusions.intersection(plan["ids"]))
            self.assertTrue(set(prior)-{target} <= set(result["plans"][0]["ids"]))
            prior = result["plans"][0]["ids"]

    def test_no_solution_is_not_repaired_by_b_with_relaxed_constraints(self):
        rows = list(core._demo_rows())
        client = ModelDouble([])
        result = execute({"budget_fen": 1, "text": "保持预算"}, solve,
                         lambda: deepcopy(rows), client)
        self.assertEqual(result["status"], "infeasible")
        self.assertEqual(result["plans"], [])
        self.assertEqual(client.calls, 1)  # No review response requested on infeasibility.
        self.assertTrue(any("预算" in warning for warning in result["warnings"]))

    def test_existing_b_timeout_limitation_is_recorded_without_provider_calls(self):
        rows = list(core._demo_rows())
        incumbent = solve({}, rows)
        incumbent["status"] = "degraded"
        incumbent["warnings"] = ["受控测试替身：有已校验可行解但搜索超时，未证最优。"]
        client = ModelDouble([])
        result = execute({"text": "保持已确认条件"}, lambda *_: incumbent,
                         lambda: deepcopy(rows), client)
        # Current merged B refuses degraded tool results. This is an explicit
        # coordination limit, not a claim that incumbent forwarding is fixed.
        self.assertEqual(result["status"], "degraded")
        self.assertEqual(result["plans"], [])
        self.assertEqual(client.calls, 1)
        self.assertFalse(any("超时" in warning for warning in result["warnings"]))

    @unittest.skipUnless(importlib.util.find_spec("ortools"), "optional OR-Tools unavailable")
    def test_optional_same_process_warmup_imports_dependency(self):
        result = warmup()
        self.assertTrue(result["dependency_imported"])
        self.assertEqual(result["backend"], "cp_sat")
        self.assertGreaterEqual(result["import_ms"], 0)


if __name__ == "__main__":
    unittest.main()
