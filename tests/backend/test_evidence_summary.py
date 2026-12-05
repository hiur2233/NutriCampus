"""Regression checks for the generated course reports."""
import csv
from datetime import date
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import summarize_evidence as reports


def event(i, mode, status, cost=None):
    return dict(event_id=f"run-{i}",task_id="TASK-009",member="B",
                timestamp="2026-12-01T17:30:00+00:00",category="model_call",
                name="model",platform="provider",model="model",status=status,
                environment="product_runtime",mode=mode,source=None,version=None,
                metrics={"cost":cost,"currency":"USD" if cost is not None else None,"run_id":str(i)},
                description="调用",outcome="检查返回",evidence=["docs/report.md"],limitations=None)


class ReportsTest(unittest.TestCase):
    def test_live_mock_fail_unknown_and_timezone(self):
        records=[event(1,"live","verified",0.2),event(2,"mock","verified",100),event(3,"live","failed")]
        with tempfile.TemporaryDirectory() as tmp, patch.object(reports,"load_events",return_value=records):
            root=Path(tmp)
            out=root/"out"
            n=reports.render(root,out,since=date(2026,12,2),member="B",task="TASK-009",category="model_call")
            self.assertEqual(n,3)
            self.assertEqual(len(list(out.iterdir())),12)
            summary=(out/"AI_DEVELOPMENT_SUMMARY.md").read_text(encoding="utf8")
            self.assertIn("真实生成请求 2 次，其中记录失败或未有 HTTP 200 回执 1 次",summary)
            self.assertIn("USD 已知费用：0.2",summary)
            self.assertIn("input_tokens：暂无证据",summary)
            with (out/"MODEL_USAGE_SUMMARY.csv").open(encoding="utf-8-sig",newline="") as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual(rows[-1]["cost"],"")
            self.assertNotIn("run-2",(out/"PRESENTATION_MATERIALS.md").read_text(encoding="utf8"))
            self.assertEqual(reports.render(root,out,member="A"),0)
            self.assertIn("暂无证据",(out/"MODEL_USAGE_SUMMARY.csv").read_text(encoding="utf-8-sig"))

    def test_aggregate_run_and_authentication_are_counted_separately(self):
        batch = event(4, "live", "verified")
        batch["metrics"].update(calls=4, http_200=3, input_tokens=110)
        auth = event(5, "live", "verified")
        auth["name"] = "DeepSeek / authentication"
        helper = event(6, "mock", "verified")
        helper["metrics"]["calls"] = 30
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            reports, "load_events", return_value=[batch, auth, helper],
        ):
            directory = Path(tmp)
            reports.render(directory, directory)
            summary = (directory / "AI_DEVELOPMENT_SUMMARY.md").read_text("utf8")
            self.assertIn("真实生成请求 4 次，其中记录失败或未有 HTTP 200 回执 1 次", summary)
            self.assertIn("非生成请求 1 次", summary)
            with (directory / "MODEL_USAGE_SUMMARY.csv").open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([(r["request_kind"], r["requests"]) for r in rows],
                             [("generation", "4"), ("authentication", "1"), ("not_live", "0")])

    def test_spreadsheet_formula_is_neutralized(self):
        self.assertEqual(reports.csv_value(" =DANGEROUS()"),"' =DANGEROUS()")


if __name__=="__main__":
    unittest.main()
