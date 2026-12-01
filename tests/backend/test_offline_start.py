"""Launch the public CLI with only a new temporary database and config."""
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest

from services.api.config import SETTINGS


ROOT = Path(__file__).resolve().parents[2]
STARTED = re.compile(r"NutriCampus API: http://127\.0\.0\.1:(\d+)/api/status")


class OfflineStartTest(unittest.TestCase):
    def test_clean_offline_launch(self):
        with TemporaryDirectory(prefix="nutricampus-offline-") as tmp:
            folder = Path(tmp)
            db = folder / "menu.sqlite3"
            settings = folder / "demo.env"
            settings.write_text(f"NUTRICAMPUS_DB={db}\nNUTRICAMPUS_ENABLE_LIVE=0\n", encoding="utf-8")
            env = {key: value for key, value in os.environ.items() if key.upper() not in SETTINGS}
            env["PYTHONUTF8"] = "1"

            path = folder / "server.txt"
            with path.open("wb") as log, subprocess.Popen(
                [sys.executable, "-m", "services.api.server", "--port", "0", "--env-file", str(settings)],
                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT
            ) as process:
                try:
                    port = self.wait_for_start(process, path)
                    self.check_api(port)
                    self.assertTrue(db.is_file(), "CLI did not use the configured temporary SQLite path")
                finally:
                    if process.poll() is None:
                        process.terminate()
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait(timeout=5)

    def wait_for_start(self, process, log):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            output = log.read_text(encoding="utf-8", errors="replace")
            match = STARTED.search(output)
            if match:
                return int(match[1])
            if process.poll() is not None:
                break
            time.sleep(0.05)
        self.fail("HTTP CLI did not start:\n" + output)

    def check_api(self, port):
        def call(route, payload=None, mime="application/json"):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                body = None if payload is None else json.dumps(payload).encode("utf-8")
                conn.request("GET" if body is None else "POST", route, body, {"Content-Type": mime})
                response = conn.getresponse()
                return response.status, json.loads(response.read())
            finally:
                conn.close()

        self.assertEqual(call("/api/status"), (200, {"api_version": "1", "model_configured": False}))
        status, menu = call("/api/menu")
        self.assertEqual(status, 200)
        self.assertEqual(len(menu["dishes"]), 27)
        self.assertTrue(all(item["origin"] == "demo" for item in menu["dishes"]))
        status, result = call("/api/plan", {"budget_fen": 1500, "taste": "mild", "prefs": ["noEgg"]})
        self.assertEqual((status, result["status"], result["mode"]), (200, "ok", "rule"))
        self.assertTrue(result["plans"])
        for plan in result["plans"]:
            self.assertLessEqual(plan["price_fen"], 1500)
            self.assertEqual(plan["nutrition"]["method"], "template_demo")
            self.assertTrue(all(d["egg"] is False and d["spicy"] is False for d in plan["items"]))
        status, chat = call("/api/chat", {"text": "换一道菜"})
        self.assertEqual((status, chat["status"], chat["plans"]), (200, "needs_clarification", []))
        status, preview = call("/api/menu-preview", {})
        self.assertEqual((status, preview["error"]["code"]), (503, "VISION_UNAVAILABLE"))
