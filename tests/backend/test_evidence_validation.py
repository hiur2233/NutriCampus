import json
import shutil
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_evidence import load_events


class EvidenceValidation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "docs/evidence/A/TASK-014.jsonl"
        self.path.parent.mkdir(parents=True)
        shutil.copy(ROOT / "docs/evidence/schema.json", self.path.parents[1])
        (self.root / "TASKS.md").write_text("|TASK-014 统计|A 待审核|", encoding="utf-8")
        self.event = dict(event_id="record-1", task_id="TASK-014", member="A",
            timestamp=None, category="tool", name="Python", platform=None, model=None,
            source=None, version=None, status="used", mode="local", environment="development",
            description="检查证据格式", outcome=None, evidence=["TASKS.md"], metrics={}, limitations=None)

    def save(self, *events):
        self.path.write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")

    def test_valid_and_dedup(self):
        self.save(self.event, self.event)
        with self.assertRaisesRegex(ValueError, "重复 event_id"):
            load_events(self.root)
        self.assertEqual(load_events(self.root, deduplicate=True), [self.event])

    def test_conflicting_duplicate(self):
        self.save(self.event, dict(self.event, outcome="另一结果"))
        with self.assertRaisesRegex(ValueError, "重复 event_id"):
            load_events(self.root, deduplicate=True)

    def test_bad_cases(self):
        for patch in [dict(evidence=["../private"]),dict(evidence=["missing"]),
                      dict(member="C"),dict(status="done"),dict(metrics={"cost":1}),
                      dict(description="api_key="+"x"*30),dict(event_id="TASK-014-example-1"),
                      dict(timestamp="2026-12-01"),dict(evidence=[]),dict(category="test")]:
            with self.subTest(patch=list(patch)):
                self.save(dict(self.event, **patch))
                with self.assertRaises(ValueError):
                    load_events(self.root)

    def test_non_utf8_and_duplicate_fields(self):
        for raw in [b"\xff",b'{"a":1,"a":2}',b"not json"]:
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                load_events(self.root)

    def test_real_run_duplicate(self):
        first=dict(self.event, category="model_call",mode="live",metrics={"run_id":"abc"})
        self.save(first,dict(first,event_id="record-2"))
        with self.assertRaisesRegex(ValueError,"重复运行"):
            load_events(self.root, deduplicate=True)

    def test_unassigned_task(self):
        (self.root / "TASKS.md").write_text("|TASK-014 统计|B 待审核|",encoding="utf-8")
        self.save(self.event)
        with self.assertRaisesRegex(ValueError,"任务归属"):
            load_events(self.root)

    def test_fixture_outside_evidence_ignored(self):
        case=self.root/"tests/cases/fixture.jsonl"
        case.parent.mkdir(parents=True)
        case.write_text("invalid test data",encoding="utf-8")
        self.assertEqual(load_events(self.root),[])


if __name__ == "__main__":
    unittest.main()
