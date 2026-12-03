"""PR #13 public OCR reference data: actual import, without claiming human review."""
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from services.api import campus_menu
from services.api.optimization import solve_cp_sat, validate_plan
from services.api.optimization.validation import validate_dishes


class AuthorizedCampusSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        target = Path(temp.name) / "reference.sqlite3"
        cls.csv = Path("services/api/campus_data/zjut-20261202.csv")
        cls.stats = campus_menu.import_catalog(
            cls.csv, Path("services/api/campus_data/zjut-20261202-sources.csv"), path=target)
        with patch.dict(os.environ, {"NUTRICAMPUS_CAMPUS_DB": str(target)}):
            cls.rows = campus_menu.menu()

    def test_snapshot_matches_published_import_and_keeps_unknown_facts(self):
        self.assertEqual(hashlib.sha256(self.csv.read_bytes()).hexdigest(),
                         "df9892e235b552aa9d94ec13633d9e91ecd9319da83ec93e6867126a2b1e41bc")
        self.assertEqual(self.stats["raw"], 1479)
        self.assertEqual(self.stats["imported"], 1197)
        self.assertEqual(self.stats["retained_candidates"], 282)
        self.assertEqual(Counter(row["canteen"] for row in self.rows), {"养贤府": 767, "家和堂": 430})
        snapshot = json.dumps(self.rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(snapshot).hexdigest(),
                         "ba1d7fb99deb1f294eae4d24ed3777210f61d623be1ff3d5a3488e08a2eed480")
        self.assertTrue(all(row["review_state"] == "needs_review" and row["supply_status"] == "unknown"
                            for row in self.rows))
        self.assertTrue(all(row[tag] is None for row in self.rows
                            for tag in ("egg", "meat", "mushroom", "spicy")))

    def test_all_public_fixed_order_units_pass_without_price_or_category_changes(self):
        checked = validate_dishes(self.rows)
        self.assertEqual(checked, self.rows)
        self.assertEqual(set(row["price_unit"] for row in self.rows), {"份", "套", "个", "根", "只"})
        self.assertTrue(any(row["price_basis"] == "package" and row["price_unit"] == "份" for row in self.rows))

    @unittest.skipUnless(importlib.util.find_spec("ortools"), "optional OR-Tools unavailable")
    def test_real_reference_canteens_use_cp_sat_and_unknown_exclusion_is_infeasible(self):
        for payload in ({}, {"canteen": "养贤府"}, {"canteen": "家和堂"}, {"prefs": ["noEgg"]}):
            with self.subTest(payload=payload):
                result = solve_cp_sat(payload, self.rows)
                self.assertEqual(result["status"], "infeasible" if payload.get("prefs") else "ok")
                self.assertEqual(result["diagnostics"]["backend"], "cp_sat")
                for plan in result["plans"]:
                    self.assertTrue(validate_plan(plan["ids"], payload, self.rows)["pass"])
                    self.assertEqual(plan["nutrition"]["method"], "unknown")
                    self.assertTrue(all(row["supply_status"] == "unknown" for row in plan["items"]))


if __name__ == "__main__":
    unittest.main()
