"""Run from repository root with python -m services.api.server."""
import argparse
from email import policy
from email.parser import BytesParser
import json
import logging
from mimetypes import guess_type
import os
from pathlib import Path
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from . import campus_menu, config, core
from .integrations import Integrations


LOG = logging.getLogger(__name__)
IMAGE_LIMIT = 5 * 1024 * 1024
JSON_LIMIT = 128 * 1024


class RequestProblem(ValueError):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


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
    integrations = Integrations()
    web_dir = None
    menu_mode = "snapshot"

    def respond(self, status, body):
        data = json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_bytes(status, data, "application/json; charset=utf-8")

    def send_bytes(self, status, data, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def problem(self, status, code, message):
        self.respond(status, {"error": {"code": code, "message": message}})

    def menu_snapshot(self):
        if self.menu_mode == "campus":
            return campus_menu.enriched_menu()
        if self.menu_mode == "demo":
            return [{key: row[key] for key in core.COLUMNS}
                    for row in sorted(core._demo_rows(), key=lambda row: row["id"])]
        return core.menu()

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/status":
            status = {"api_version": "1",
                      "model_configured": bool(self.integrations.live and self.integrations.agent
                                               and config.text_model_configured())}
            if self.menu_mode != "snapshot":
                status["menu_mode"] = self.menu_mode
            self.respond(200, status)
        elif path == "/api/menu":
            try:
                dishes = self.menu_snapshot()
                if self.menu_mode == "campus":
                    self.respond(200, {
                        "dishes": [campus_menu.public_dish(item) for item in dishes],
                        "menu_mode": "campus", "school": campus_menu.SCHOOL,
                        "notice": campus_menu.NOTICE,
                    })
                else:
                    self.respond(200, {"dishes": dishes})
            except campus_menu.CatalogUnavailable as error:
                self.problem(503, "MENU_UNAVAILABLE", str(error))
            except (OSError, sqlite3.Error):
                self.problem(503, "MENU_UNAVAILABLE", "菜单数据库暂不可用")
        elif self.web_dir is None or path == "/api" or path.startswith("/api/") or not self.static(path):
            self.problem(404, "NOT_FOUND", "接口不存在")

    def static(self, path):
        try:
            parts = unquote(path).strip("/").split("/")
            if any(p.startswith(".") or any(c in p for c in "\\:\x00") for p in parts):
                return False
            candidate = (self.web_dir / ("/".join(parts) or "index.html")).resolve()
            if not candidate.is_relative_to(self.web_dir) or not candidate.is_file():
                return False
            data = candidate.read_bytes()
        except (ValueError, OSError):
            return False
        # Windows may register application/javascript while the frontend uses
        # the same text/javascript response type on all platforms.
        content_type = ("text/javascript" if candidate.suffix.lower() in (".js", ".mjs")
                        else guess_type(candidate.name)[0] or "application/octet-stream")
        self.send_bytes(200, data, content_type)
        return True

    def read_body(self, limit):
        self.close_connection = True
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit() or self.headers.get("Transfer-Encoding"):
            raise ValueError("缺少有效的 Content-Length")
        size = int(lengths[0])
        if size > limit:
            raise RequestProblem(413, "TOO_LARGE", "请求体过大")
        self.connection.settimeout(10)
        try:
            data = self.rfile.read(size)
        except TimeoutError:
            raise ValueError("读取请求超时") from None
        if len(data) != size:
            raise ValueError("请求体不完整")
        return data

    def menu_preview(self):
        if not (self.integrations.live and self.integrations.preview and config.vision_model_configured()):
            self.problem(503, "VISION_UNAVAILABLE", "菜单识别未启用")
            return
        if self.headers.get_content_type() != "multipart/form-data":
            raise RequestProblem(415, "INVALID_MEDIA", "请上传 multipart/form-data 图片")
        header = self.headers["Content-Type"]
        if "\r" in header or "\n" in header:
            raise ValueError("Content-Type 无效")
        raw = self.read_body(IMAGE_LIMIT + 65536)
        message = BytesParser(policy=policy.default).parsebytes(
            b"Content-Type: " + header.encode("ascii") + b"\r\n\r\n" + raw
        )
        parts = list(message.iter_parts())
        if message.defects or len(parts) != 1:
            raise ValueError("请提供单个 image 字段")
        part = parts[0]
        if (part.get_content_disposition() != "form-data"
                or part.get_param("name", header="content-disposition") != "image"
                or part.is_multipart()):
            raise ValueError("请提供单个 image 字段")
        mime = part.get_content_type()
        image = part.get_payload(decode=True)
        magic = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG\r\n\x1a\n"}
        if mime not in magic or not image or not image.startswith(magic[mime]):
            raise RequestProblem(415, "INVALID_MEDIA", "图片须为 JPEG 或 PNG")
        if len(image) > IMAGE_LIMIT:
            raise RequestProblem(413, "TOO_LARGE", "图片超过 5 MiB")
        try:
            result = self.integrations.preview(image, mime)
            fields = ("name", "price_text", "unit", "spec", "window")
            if not isinstance(result, dict) or result.get("status") != "draft":
                raise ValueError("expected draft")
            rows, warnings = result.get("rows"), result.get("warnings")
            if not isinstance(rows, list) or not isinstance(warnings, list) or not all(
                isinstance(w, str) for w in warnings
            ) or any(not isinstance(row, dict) or any(
                row.get(k) is not None and not isinstance(row[k], str) for k in fields
            ) for row in rows):
                raise ValueError("invalid draft fields")
            draft = {"status": "draft", "rows": [{k: row.get(k) for k in fields} for row in rows],
                     "warnings": warnings}
        except Exception as exc:
            LOG.warning("Preview integration unavailable (%s)", type(exc).__name__)
            self.problem(503, "VISION_UNAVAILABLE", "菜单图片暂无法识别")
            return
        self.respond(200, draft)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in ("/api/plan", "/api/chat", "/api/menu-preview", "/api/knowledge"):
            self.problem(404, "NOT_FOUND", "接口不存在")
            return
        try:
            if path == "/api/menu-preview":
                self.menu_preview()
                return
            if self.headers.get_content_type() != "application/json":
                raise RequestProblem(415, "INVALID_MEDIA", "请使用 application/json")
            payload = json.loads(self.read_body(JSON_LIMIT).decode("utf-8"),
                                 object_pairs_hook=strict_object, parse_constant=reject_constant)
            if not isinstance(payload, dict):
                raise ValueError("请求体应为对象")
            if path == "/api/knowledge":
                question = payload.get("question")
                if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500:
                    raise ValueError("question 应为 1 至 500 字")
                if self.integrations.knowledge is None:
                    self.problem(503, "KNOWLEDGE_UNAVAILABLE", "知识模块未配置")
                    return
                # With live disabled B still runs retrieval, but its model client
                # receives an explicit offline environment.
                if self.integrations.live:
                    answer = self.integrations.knowledge(question)
                else:
                    from agents.model import ModelClient
                    answer = self.integrations.knowledge(question, client=ModelClient(env={}))
                self.respond(200, answer)
                return
            if path == "/api/chat":
                text = payload.get("text")
                if not isinstance(text, str) or not text.strip() or len(text) > 500:
                    raise ValueError("text 应为 1 至 500 字")
            core._conditions(payload)
            reference_prefs = payload.get("preference_basis")
            if reference_prefs is not None and (
                reference_prefs != "reference" or path != "/api/plan" or self.menu_mode != "campus"
            ):
                raise ValueError("配料参考筛选仅适用于校园菜单的表单配餐")
            dishes = self.menu_snapshot()
            if path == "/api/chat":
                result = self.integrations.chat(payload, dishes, config.text_model_configured())
            elif reference_prefs == "reference":
                result = self.integrations.plan_with_ingredient_reference(payload, dishes)
            else:
                result = self.integrations.plan(payload, dishes)
            if self.menu_mode == "campus":
                result["menu_mode"] = "campus"
                result["warnings"].insert(0, campus_menu.NOTICE)
                actual = result["confirmed_conditions"] or payload
                conditions = core._conditions(actual)
                if result["status"] == "infeasible" and conditions["tags"] and reference_prefs is None:
                    no_cap = {**actual, "budget_fen": 100000}
                    if (not campus_menu.solver_candidates(no_cap, dishes)
                            and campus_menu.solver_candidates({**no_cap, "prefs": []}, dishes)):
                        result["no_solution_reason"] = "ingredient_information"
                        result["warnings"].append("当前条件下缺少已确认符合忌口的菜品。")
                for plan in result["plans"]:
                    plan["items"] = [campus_menu.public_dish(item) for item in plan["items"]]
            self.respond(200, result)
        except RequestProblem as error:
            self.problem(error.status, error.code, str(error))
        except (ValueError, RecursionError) as error:
            self.problem(400, "INVALID_INPUT", str(error))
        except campus_menu.CatalogUnavailable as error:
            self.problem(503, "MENU_UNAVAILABLE", str(error))
        except (OSError, sqlite3.Error):
            self.problem(503, "MENU_UNAVAILABLE", "菜单数据库暂不可用")
        except RuntimeError as error:
            LOG.warning("Planning unavailable (%s)", type(error).__name__)
            self.problem(503, "PLAN_UNAVAILABLE", "配餐暂不可用")


def main():
    parser = argparse.ArgumentParser(description="NutriCampus 本地 API")
    parser.add_argument("--port", type=int)
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--web-dir", type=Path)
    parser.add_argument("--menu-mode", choices=("campus", "demo", "snapshot"))
    args = parser.parse_args()
    try:
        if args.env_file is not None or Path(".env").is_file():
            config.load_env(args.env_file or ".env")
        port = args.port if args.port is not None else int(os.environ.get("API_PORT", "8000"))
        if not 0 <= port <= 65535:
            raise ValueError("API_PORT 必须为 0 到 65535 的整数")
        menu_mode = args.menu_mode or campus_menu.mode()
        if menu_mode == "campus":
            campus_menu.menu()
        configured_web = os.environ.get("NUTRICAMPUS_WEB_DIR")
        web = args.web_dir or (Path(configured_web) if configured_web else None)
        if web and not (web / "index.html").is_file():
            raise ValueError("前端构建目录缺少 index.html")
    except (ValueError, OSError) as error:
        parser.error(str(error))
    APIHandler.menu_mode = menu_mode
    APIHandler.web_dir = web.resolve() if web else None
    APIHandler.integrations = Integrations.from_environment()
    if APIHandler.integrations.live:
        logging.basicConfig(level=logging.INFO, format="%(name)s %(message)s")
    with ThreadingHTTPServer(("127.0.0.1", port), APIHandler) as server:
        print(f"NutriCampus API: http://127.0.0.1:{server.server_port}/api/status", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()

