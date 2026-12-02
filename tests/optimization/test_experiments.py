"""TASK-010 experiment controls, artifact integrity and failure accounting."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from services.api.optimization import experiments


class ExperimentControlsTests(unittest.TestCase):
    def test_invalid_run_options_leave_no_output(self):
        invalid = [(0, 5), (101, 5), (True, 5), (1.5, 5), ("1", 5),
                   (1, 0), (1, -1), (1, 60.001), (1, float("nan")),
                   (1, float("inf")), (1, True), (1, "5")]
        with TemporaryDirectory() as folder:
            for index, (repeat, limit) in enumerate(invalid):
                with self.subTest(repeat=repeat, time_limit_s=limit):
                    output = Path(folder) / f"rejected-{index}"
                    with self.assertRaises(ValueError):
                        experiments.run(output, repeat, limit)
                    self.assertFalse(output.exists())

    def test_invalid_cli_exits_two_without_files(self):
        invalid = [("--repeat", "0"), ("--repeat", "101"), ("--repeat", "1.5"),
                   ("--time-limit-s", "0"), ("--time-limit-s", "61"),
                   ("--time-limit-s", "nan"), ("--time-limit-s", "inf")]
        with TemporaryDirectory() as folder:
            for index, options in enumerate(invalid):
                with self.subTest(options=options):
                    output = Path(folder) / f"cli-rejected-{index}"
                    with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                        experiments.main(["--out", str(output), *options])
                    self.assertEqual(raised.exception.code, 2)
                    self.assertFalse(output.exists())

    def test_existing_output_is_never_overwritten(self):
        with TemporaryDirectory() as folder:
            output = Path(folder) / "existing"
            output.mkdir()
            sentinel = output / "manifest.json"
            original = b"prior experiment must remain intact\n"
            sentinel.write_bytes(original)
            with self.assertRaises(FileExistsError):
                experiments.run(output)
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                experiments.main(["--out", str(output)])
            self.assertEqual(raised.exception.code, 2)
            self.assertEqual(sentinel.read_bytes(), original)
            self.assertEqual(sorted(p.name for p in output.iterdir()), ["manifest.json"])

    def test_solver_exceptions_are_observed_and_counted_as_failures(self):
        fixtures = [("small-controlled", "synthetic test fixture", experiments._synthetic(6))]
        with TemporaryDirectory() as folder, patch.object(experiments, "datasets", return_value=fixtures), \
                patch.object(experiments, "solve_cp_sat", side_effect=TimeoutError("controlled test failure")):
            output = Path(folder) / "failed-run"
            captured = io.StringIO()
            with redirect_stdout(captured):
                code = experiments.main(["--out", str(output), "--repeat", "1"])
            self.assertEqual(code, 1)
            summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            observations = [json.loads(line) for line in (output / "observations.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(summary["attempted"], 24)
            self.assertEqual(summary["passed"], 12)
            self.assertEqual(summary["failed"], 12)
            self.assertEqual(summary["paired"]["enumeration_only_passed"], 12)
            failed = [row for row in observations if row["variant"] == "cp_sat"]
            self.assertEqual(len(failed), 12)
            self.assertTrue(all(row["error"]["type"] == "TimeoutError" for row in failed))
            self.assertTrue(all(row["status"] == "error" and row["score"]["passed"] is False for row in failed))
            self.assertEqual(json.loads(captured.getvalue())["failed"], 12)

    @unittest.skipUnless(importlib.util.find_spec("ortools"), "Optional OR-Tools is not installed")
    def test_actual_small_engines_match_exhaustive_oracle_and_preserve_manifest(self):
        dishes = experiments._synthetic(6)
        fixtures = [("small-real-engines", "synthetic test fixture", dishes)]
        with TemporaryDirectory() as folder, patch.object(experiments, "datasets", return_value=fixtures):
            output = Path(folder) / "actual-small"
            summary = experiments.run(output, repeat=1, time_limit_s=5)
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            observations = [json.loads(line) for line in (output / "observations.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(summary["attempted"], 24)
            self.assertEqual(summary["failed"], 0)
            self.assertEqual(summary["paired"]["both_passed"], 12)
            self.assertEqual(len(observations), 24)
            self.assertEqual({row["run_id"] for row in observations}, {manifest["run_id"]})
            self.assertTrue(all(row["duration_ms"] >= 0 for row in observations))
            self.assertTrue(all(row["reference"]["method"].startswith("all subsets") for row in observations))
            self.assertTrue(all(row["score"]["violating_plans"] == 0 for row in observations))
            self.assertTrue(all(row["score"]["objective_ok"] for row in observations))
            self.assertEqual(manifest["seed"], 0)
            self.assertEqual(manifest["threads"], 1)
            self.assertEqual(manifest["datasets"][0]["sha256"], experiments._digest(dishes))
            specs = [dict(case, dataset=fixtures[0][0], dataset_source=fixtures[0][1], dataset_size=6)
                     for case in experiments.cases(dishes)]
            self.assertEqual(manifest["dataset_sha256"], experiments._digest(specs))
            source = Path(experiments.__file__)
            relative = str(source.relative_to(experiments.ROOT))
            self.assertEqual(manifest["file_sha256"][relative], hashlib.sha256(source.read_bytes()).hexdigest())
            first_variants = [row["variant"] for row in observations[::2]]
            self.assertEqual(first_variants[:4], ["enumeration", "cp_sat", "enumeration", "cp_sat"])


if __name__ == "__main__":
    unittest.main()
