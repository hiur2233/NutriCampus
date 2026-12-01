"""Run from repository root with python -m services.api.server."""
import argparse
import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import core


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field: " + key)
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("Invalid JSON number: " + value)


class APIHandler(BaseHTTPRequestHandler):
    def respond(self, status, body):
        data = json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def problem(self, status, code, message):
        self.respond(status, {"error": {"code": code, "message": message}})

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/status":
            configured = all(os.environ.get(k, "").strip() for k in
                             ("MODEL_API_KEY", "MODEL_BASE_URL", "TEXT_MODEL_ID"))
            self.respond(200, {"api_version": "1", "model_configured": configured})
        elif path == "/api/menu":
            try:
                self.respond(200, {"dishes": core.menu()})
            except (OSError, sqlite3.Error):
                self.problem(503, "MENU_UNAVAILABLE", "菜单数据库暂不可用")
        else:
            self.problem(404, "NOT_FOUND", "接口不存在")

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == "/api/menu-preview":
            self.problem(503, "VISION_UNAVAILABLE", "菜单识别模块尚未接入")
            return
        if path not in ("/api/plan", "/api/chat"):
            self.problem(404, "NOT_FOUND", "接口不存在")
            return
        if self.headers.get_content_type() != "application/json":
            self.problem(415, "INVALID_MEDIA", "请使用 application/json")
            return
        try:
            size = int(self.headers.get("Content-Length", "-1"))
            if size < 0:
                raise ValueError("缺少有效的 Content-Length")
            if size > 128 * 1024:
                self.problem(413, "TOO_LARGE", "配餐请求过大")
                return
            payload = json.loads(self.rfile.read(size).decode("utf-8"),
                                 object_pairs_hook=strict_object, parse_constant=reject_constant)
            if not isinstance(payload, dict):
                raise ValueError("请求体应为对象")
            if path == "/api/chat":
                text = payload.get("text")
                if not isinstance(text, str) or not 1 <= len(text.strip()) <= 500:
                    raise ValueError("text 应为 1 至 500 字")
                core._conditions(payload)
                self.respond(200, {"status": "needs_clarification", "mode": "rule",
                                   "plans": [], "events": [],
                                   "warnings": ["对话模块尚未接入。请将要求确认到条件表单后生成餐盘。"]})
                return
            result = core.plan(payload)
            result["events"] = [{"node": "solve", "status": "completed",
                                 "detail": f"已枚举 {result['candidate_count']} 个可行餐盘"},
                                {"node": "validate", "status": "completed" if result["checks"] else "skipped",
                                 "detail": f"独立复核 {len(result['checks'])} 个方案"}]
            self.respond(200, result)
        except (ValueError, RecursionError) as error:
            self.problem(400, "INVALID_INPUT", str(error))
        except (OSError, sqlite3.Error):
            self.problem(503, "MENU_UNAVAILABLE", "菜单数据库暂不可用")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NutriCampus 本地 API")
    parser.add_argument("--port", type=int, default=8000)
    with ThreadingHTTPServer(("127.0.0.1", parser.parse_args().port), APIHandler) as server:
        print(f"NutriCampus API: http://127.0.0.1:{server.server_port}/api/status", flush=True)
        server.serve_forever()

