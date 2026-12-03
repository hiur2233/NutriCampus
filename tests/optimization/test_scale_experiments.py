"""TASK-010 scale runner provenance, bounded pairing and truthful failure metrics."""
from contextlib import redirect_stderr
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from services.api.optimization import scale_experiments as scale


class ScaleExperimentTests(unittest.TestCase):
    def test_seeded_data_is_reproducible_and_profiles_control_combo_density(self):
        first = scale._synthetic(1479, "mixed", 7)
        self.assertEqual(first, scale._synthetic(1479, "mixed", 7))
        self.assertNotEqual(scale._sha(first), scale._sha(scale._synthetic(1479, "mixed", 8)))
        self.assertEqual(len({dish["id"] for dish in first}), 1479)
        self.assertTrue(all(dish["origin"] == "demo" for dish in first))
        self.assertTrue(all("not collected" in dish["source"] for dish in first))
        self.assertTrue(any(dish["egg"] is None for dish in first))
        self.assertTrue(any(not dish["available"] for dish in first))
        triple = scale._synthetic(1000, "triple-heavy", 7)
        combo = scale._synthetic(1000, "combo-heavy", 7)
        self.assertLess(sum(dish["category"] == "套餐" for dish in triple), 50)
        self.assertGreater(sum(dish["category"] == "套餐" for dish in combo), 600)

    def test_rejected_parameters_leave_no_directory(self):
        invalid = [{"repeat": True}, {"repeat": 0}, {"time_limit_s": 61},
                   {"time_limit_s": float("nan")}, {"sizes": []}, {"sizes": [6, 6]},
                   {"sizes": [10001]}, {"sizes": [True]}, {"profile": "unknown"},
                   {"seed": -1}, {"snapshot_kind": "campus_reference"}, {"prune": "false"}]
        with TemporaryDirectory() as folder:
            for index, kwargs in enumerate(invalid):
                with self.subTest(kwargs=kwargs):
                    output = Path(folder) / str(index)
                    with self.assertRaises(ValueError):
                        scale.run(output, **kwargs)
                    self.assertFalse(output.exists())
            output = Path(folder) / "cli"
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                scale.main(["--out", str(output), "--time-limit-s", "61"])
            self.assertEqual(raised.exception.code, 2)
            self.assertFalse(output.exists())

    def test_existing_results_cannot_be_overwritten(self):
        with TemporaryDirectory() as folder:
            output = Path(folder) / "existing"
            output.mkdir()
            sentinel = output / "manifest.json"
            sentinel.write_text("original", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                scale.run(output, sizes=[6], repeat=1)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "original")
            self.assertEqual([path.name for path in output.iterdir()], ["manifest.json"])

    def test_snapshot_kind_is_explicit_self_declaration_not_human_verification(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "reference.json"
            source.write_text(json.dumps({"dishes": scale._synthetic(6)}), encoding="utf-8")
            dataset = scale.load_snapshot(source, "verified_snapshot")
            self.assertEqual(dataset["kind"], "verified_snapshot")
            self.assertIn("no human/factual verification", dataset["verification"])
            self.assertEqual(dataset["source_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
            with self.assertRaises(ValueError):
                scale.run(Path(folder) / "missing-kind", sizes=[], snapshot=source)
            self.assertFalse((Path(folder) / "missing-kind").exists())
            source.write_text('{"dishes":[{"id":"bad"}]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                scale.run(Path(folder) / "bad-shape", sizes=[], snapshot=source, snapshot_kind="campus_reference")
            self.assertFalse((Path(folder) / "bad-shape").exists())

    def test_feasible_timeout_remains_in_attempted_denominator_and_not_in_optimal_pairs(self):
        dishes = scale._synthetic(6)
        result = scale.solve_enumeration({}, dishes)
        self.assertTrue(result["plans"])
        result["status"] = "degraded"
        result["diagnostics"]["termination"] = "feasible_timeout"
        result["diagnostics"]["primary_optimal"] = False
        score = scale.score_result(result, {}, dishes)
        self.assertTrue(score["feasible"])
        self.assertTrue(score["timed_out"])
        self.assertFalse(score["completion_passed"])
        self.assertFalse(score["primary_optimal"])
        row = {"dataset": "controlled", "scenario": "balanced", "repeat": 0,
               "kind": "synthetic", "size": 6, "goal": "balanced", "duration_ms": 2000,
               "error": None, "diagnostics": result["diagnostics"], "score": score}
        rows = [dict(deepcopy(row), variant=variant) for variant in ("enumeration", "cp_sat")]
        summary = scale.summarize(rows)
        self.assertEqual(summary["attempted"], 2)
        self.assertEqual(summary["failed_or_incomplete"], 2)
        self.assertEqual(summary["feasible"], 2)
        self.assertEqual(summary["timeouts"], 2)
        self.assertEqual(summary["paired"]["both_feasible"], 1)
        self.assertEqual(summary["paired"]["both_primary_proved"], 0)
        self.assertEqual(summary["paired"]["neither_completed"], 1)

    def test_direct_adapters_have_fixed_bounded_options(self):
        request = {"payload": {}, "dishes": []}
        with patch.object(scale, "solve_enumeration", return_value={"marker": "enum"}) as enum:
            self.assertEqual(scale.enum_evaluate(request), {"marker": "enum"})
            enum.assert_called_once_with({}, [], time_limit_s=2.0)
        with patch.object(scale, "solve_cp_sat", side_effect=ImportError("controlled missing dependency")) as cp:
            with self.assertRaises(ImportError):
                scale.cp_sat_evaluate(request)
            cp.assert_called_once_with({}, [], time_limit_s=2.0, seed=0, threads=1)

    def test_solver_exception_is_counted_and_recorded(self):
        with TemporaryDirectory() as folder, patch.object(scale, "solve_cp_sat", side_effect=RuntimeError("controlled failure")):
            output = Path(folder) / "failed"
            summary = scale.run(output, sizes=[6], repeat=1)
            raw = [json.loads(line) for line in (output / "observations.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(summary["attempted"], 16)
            self.assertEqual(summary["errors"], 8)
            self.assertEqual(summary["failed_or_incomplete"], 8)
            self.assertTrue(summary["failed"])
            failed = [row for row in raw if row["variant"] == "cp_sat"]
            self.assertTrue(all(row["error"]["type"] == "RuntimeError" for row in failed))

    def test_cli_no_prune_is_forwarded_to_both_solvers_and_manifest(self):
        actual_enum = scale.solve_enumeration
        actual_cp = scale.solve_cp_sat
        # Both real entry points execute; mocks only observe the explicit option.
        with TemporaryDirectory() as folder, patch.object(scale, "solve_enumeration", wraps=actual_enum) as enum, \
                patch.object(scale, "solve_cp_sat", wraps=actual_cp) as cp:
            output = Path(folder) / "unpruned"
            from contextlib import redirect_stdout
            with redirect_stdout(io.StringIO()):
                code = scale.main(["--out", str(output), "--sizes", "6", "--repeat", "1", "--no-prune"])
            if importlib.util.find_spec("ortools"):
                self.assertEqual(code, 0)
            self.assertEqual(enum.call_count, 8)
            self.assertEqual(cp.call_count, 8)
            self.assertTrue(all(call.kwargs["prune"] is False for call in enum.call_args_list + cp.call_args_list))
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertFalse(manifest["prune"])
            self.assertEqual(manifest["pruning_policy"], "none")

    @unittest.skipUnless(importlib.util.find_spec("ortools"), "optional OR-Tools unavailable")
    def test_actual_small_pair_and_source_dataset_hashes(self):
        with TemporaryDirectory() as folder:
            output = Path(folder) / "real-pair"
            with patch.object(scale.core, "plan", side_effect=AssertionError("unbounded A oracle forbidden")):
                summary = scale.run(output, sizes=[6], repeat=1, time_limit_s=2)
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            raw = [json.loads(line) for line in (output / "observations.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(summary["attempted"], 16)
            self.assertFalse(summary["failed"])
            self.assertEqual(summary["paired"]["both_completed"], 8)
            self.assertEqual(summary["paired"]["proved_objective_mismatches"], 0)
            self.assertEqual(summary["violating_plans"], 0)
            self.assertEqual(manifest["datasets"][0]["normalized_sha256"], scale._sha(scale._synthetic(6)))
            source_key = str(Path(scale.__file__).relative_to(scale.ROOT))
            self.assertEqual(hashlib.sha256((output / "runner-source.py").read_bytes()).hexdigest(), manifest["file_sha256"][source_key])
            self.assertEqual({row["run_id"] for row in raw}, {manifest["run_id"]})
            self.assertEqual(sum(row["first_call_in_process"] for row in raw), 2)
            self.assertEqual([row["variant"] for row in raw[::2]][:4], ["enumeration", "cp_sat", "enumeration", "cp_sat"])
            self.assertTrue(all(type(row["cp_module_imported_before_call"]) is bool for row in raw))
            self.assertTrue(all(row["duration_ms"] >= 0 for row in raw))
            svg = ET.parse(output / "latency.svg")
            self.assertEqual(svg.getroot().tag, "{http://www.w3.org/2000/svg}svg")
            self.assertEqual(len(svg.findall(".//{http://www.w3.org/2000/svg}polyline")), 4)


if __name__ == "__main__":
    unittest.main()
