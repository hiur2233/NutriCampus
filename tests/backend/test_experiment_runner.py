"""Regression checks of evaluation semantics and the real baseline."""
from copy import deepcopy
import unittest

from reports.experiments.baseline import Baseline, baseline_cases, enumeration
from reports.experiments.run import run_cases, summarize, validate_dataset
from reports.experiments.scoring import score


class EvaluationTest(unittest.TestCase):
    def test_real_baseline_with_unavailable_treatments(self):
        with Baseline() as baseline:
            corpus = validate_dataset(baseline_cases(baseline.menu()))
            adapters = {"optimization:enumeration": enumeration, "degradation:http": baseline.http}
            records = list(run_cases(corpus, adapters, dict.fromkeys(adapters, "local"), 1))
        report = summarize(records)
        self.assertEqual(report["without_cases"], ["intent", "workflow", "rag"])
        variants = report["variants"]
        self.assertEqual(variants["optimization:enumeration"]["passed"], 8)
        self.assertEqual(variants["optimization:enumeration"]["counts"]["violations"], 0)
        self.assertEqual(variants["degradation:http"]["by_mode"],
                         {"local": {"attempted": 4, "passed": 4}, "mock": {"attempted": 1, "passed": 1}})
        self.assertIsNone(variants["optimization:cp_sat"]["pass_rate"])
        self.assertEqual(report["comparison"]["optimization"]["pairs"], 0)

    def test_paired_intent_does_not_share_gold_or_mutable_input(self):
        def rule(request):
            self.assertNotIn("expected", request)
            request["payload"]["prefs"].clear()
            return {"intent": {"budget_fen": False, "prefs": ["noEgg"]}}

        def llm_double(request):
            self.assertEqual(request["payload"]["prefs"], ["noEgg"])
            return {"intent": {"budget_fen": 2000, "prefs": ["noEgg"]},
                    "usage": {"calls": 1, "input_tokens": 11, "output_tokens": 4},
                    "unscored_debug": "omitted"}

        case = {"id": "local-evaluator-test", "experiment": "intent",
                "input": {"text": "20元不吃鸡蛋", "payload": {"prefs": ["noEgg"]}},
                "expected": {"slots": {"budget_fen": 2000, "prefs": ["noEgg"]}}}
        corpus = {"version": "test", "source": "unit test", "split": "test", "cases": [case]}
        original = deepcopy(corpus)
        adapters = {"intent:rules": rule, "intent:llm": llm_double}
        rows = list(run_cases(validate_dataset(corpus), adapters, dict.fromkeys(adapters, "mock"), 2))
        self.assertEqual(corpus, original)
        self.assertEqual([r["variant"] for r in rows], ["rules", "llm", "llm", "rules"])
        self.assertNotIn("unscored_debug", rows[1]["result"])
        report = summarize(rows)
        self.assertEqual(report["comparison"]["intent"]["second_only"], 2)
        self.assertEqual(report["variants"]["intent:llm"]["usage"]["input_tokens"], {"sum": 22, "records": 2})

    def test_rag_separates_fact_recall_from_citation_match(self):
        expected = {"facts": [["风险", "隐患"], ["核验"]], "sources": ["S1", "S2"],
                    "forbidden": ["保证安全"], "abstained": False}
        out = score("rag", {}, expected, {"answer": "核验隐患", "citations": ["S1", "other"], "abstained": False})
        self.assertTrue(out["passed"])
        self.assertEqual((out["fact_hits"], out["citation_hits"], out["citation_total"], out["source_total"]),
                         (2, 1, 2, 2))

    def test_workflow_checks_exclusions_and_stated_prices(self):
        with Baseline() as baseline:
            dishes = baseline.menu()
            actual = enumeration({"payload": {}, "dishes": dishes})
        request = {"payload": {}, "dishes": dishes}
        forbidden = actual["plans"][0]["ids"][0]
        self.assertFalse(score("workflow", request, {"status": "ok", "required_excluded_ids": [forbidden]},
                               actual)["passed"])
        actual["plans"][0]["price_fen"] -= 1
        self.assertGreater(score("workflow", request, {"status": "ok"}, actual)["violations"], 0)

    def test_adapter_errors_do_not_disappear_from_denominator(self):
        def failed(_):
            raise TimeoutError("provider timeout")

        row = {"id": "timeout-case", "experiment": "intent", "input": {"text": "test"},
               "expected": {"slots": {"prefs": []}}}
        report = summarize(list(run_cases({"cases": [row]}, {"intent:llm": failed}, {"intent:llm": "mock"}, 1)))
        self.assertEqual(report["variants"]["intent:llm"]["pass_rate"], 0)
        self.assertEqual(report["variants"]["intent:llm"]["errors"], 1)
        self.assertIsNone(report["variants"]["intent:rules"]["pass_rate"])
