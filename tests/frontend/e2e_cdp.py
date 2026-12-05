"""TASK-011 real browser evidence through the Chrome DevTools Protocol.

This test starts the real API and a headless Microsoft Edge instance, then
exercises the same-origin page at desktop and mobile viewport sizes.

Optional test dependency:
  python -m pip install websocket-client

The script does not download a browser. On this machine the installed Edge is
used. Screenshots are written to tests/frontend/evidence/.
"""
from __future__ import annotations

import base64
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

import websocket


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps" / "web"
EVIDENCE = Path(__file__).resolve().parent / "evidence"
SHOT_PREFIX = "review-fallback-final-"
EDGE_CANDIDATES = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)


def free_port() -> int:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_json(url: str, *, timeout: float = 12) -> list[dict]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urlopen(url, timeout=1) as response:
                return json.load(response)
        except Exception:
            time.sleep(0.15)
    raise TimeoutError(f"Timed out waiting for {url}")


class CDP:
    def __init__(self, websocket_url: str):
        self.socket = websocket.create_connection(websocket_url, timeout=15)
        self.sequence = 0
        self.events: list[dict] = []

    def call(self, method: str, params: dict | None = None) -> dict:
        self.sequence += 1
        command_id = self.sequence
        self.socket.send(json.dumps({"id": command_id, "method": method, "params": params or {}}))
        while True:
            message = json.loads(self.socket.recv())
            if "method" in message:
                self.events.append(message)
            if message.get("id") == command_id:
                if "error" in message:
                    raise RuntimeError(f"CDP {method}: {message['error']}")
                return message.get("result", {})

    def evaluate(self, expression: str) -> object:
        result = self.call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "awaitPromise": True,
                "returnByValue": True,
                "userGesture": True,
            },
        )
        value = result["result"]
        if value.get("subtype") == "error":
            raise RuntimeError(value.get("description", "browser evaluation failed"))
        return value.get("value")

    def wait_for(self, expression: str, *, timeout: float = 15) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.evaluate(expression):
                return
            time.sleep(0.15)
        raise TimeoutError(f"Browser condition did not pass: {expression}")

    def screenshot(self, path: Path, *, full_page: bool = True) -> None:
        if not path.name.startswith(SHOT_PREFIX):
            path = path.with_name(SHOT_PREFIX + path.name)
        if full_page:
            metrics = self.call("Page.getLayoutMetrics")["cssContentSize"]
            clip = {
                "x": 0,
                "y": 0,
                "width": metrics["width"],
                "height": min(metrics["height"], 20000),
                "scale": 1,
            }
            result = self.call(
                "Page.captureScreenshot",
                {"format": "png", "captureBeyondViewport": True, "clip": clip},
            )
        else:
            result = self.call("Page.captureScreenshot", {"format": "png"})
        path.write_bytes(base64.b64decode(result["data"]))

    def close(self) -> None:
        self.socket.close()


def check_joint_campus(client: CDP, campus_db: Path) -> None:
    """Use the production HTTP and Agent path, replacing only model generation."""
    from dataclasses import replace
    from functools import partial
    from http.server import ThreadingHTTPServer
    from threading import Thread
    from unittest.mock import patch

    from agents.model import ModelClient
    from services.api import campus_menu, core, model_context
    from services.api.integrations import Integrations
    from services.api.knowledge import answer
    from services.api.optimization import solve, validate_plan, warmup
    from services.api.optimization.budget_policy import solve_budget
    from services.api.server import APIHandler
    from tests.agents.test_campus_dialogue import ModelDouble, RejectedReviewDouble

    class Handler(APIHandler):
        menu_mode = "campus"
        web_dir = WEB
        integrations = Integrations(solve, validate_plan,
                                    model_context.run_with_context, live=True,
                                    knowledge=partial(answer, client=ModelClient(env={})))

        def log_message(self, *args):
            pass

    def degraded_empty_agent(payload, solve, menu):
        return {
            "status": "degraded",
            "mode": "rule",
            "plans": [],
            "warnings": ["解释节点失败，且本次没有可返回的已校验餐盘。"],
            "events": [{"node": "Review", "status": "failed", "detail": "解释请求失败"}]
        }

    def feasible_timeout_solver(payload, dishes):
        result = solve_budget(payload, dishes)
        if result["plans"]:
            result["status"] = "degraded"
            result["termination"] = "feasible_timeout"
            result.setdefault("diagnostics", {})["termination"] = "feasible_timeout"
            result["warnings"] = [
                "求解达到时限；以下餐盘已通过独立校验，但未完成全部最优性证明。",
                *result.get("warnings", [])
            ]
        return result

    def submit(text):
        submitted = client.evaluate(f"""(() => {{
          const input = document.querySelector('#chat-input');
          input.value = {json.dumps(text, ensure_ascii=False)};
          input.dispatchEvent(new Event('input', {{bubbles:true}}));
          document.querySelector('#chat-form').requestSubmit();
          return window.NutriCampus.state.busy;
        }})()""")
        assert submitted, text
        client.wait_for("window.NutriCampus.state.busy === false", timeout=30)
        status, request, result = client.evaluate("window.__jointRequests['/api/chat']")
        assert status == 200, (request, result)
        return request, result

    def generate():
        client.evaluate("document.querySelector('#generate-button').click()")
        client.wait_for("window.NutriCampus.state.busy === false", timeout=30)
        status, request, result = client.evaluate("window.__jointRequests['/api/plan']")
        assert status == 200, (request, result)
        return request, result

    def screenshot(name, selector):
        client.evaluate(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{block:'center'}})")
        client.evaluate("document.querySelector('#toast-region')?.replaceChildren()")
        time.sleep(0.08)
        client.screenshot(EVIDENCE / f"joint-{name}.png", full_page=False)

    records = {"model": "ModelDouble", "paid_requests": 0}
    with patch.dict("os.environ", {"NUTRICAMPUS_CAMPUS_DB": str(campus_db)}), \
            patch("agents.workflow.ModelClient", ModelDouble), \
            patch("services.api.server.config.text_model_configured", return_value=True), \
            ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        menu = campus_menu.enriched_menu()
        assert len(menu) == 1197
        warmup()
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        original_integrations = Handler.integrations
        try:
            client.call("Emulation.setDeviceMetricsOverride",
                        {"width": 1440, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
            client.call("Page.navigate", {"url": f"http://127.0.0.1:{server.server_port}/"})
            client.wait_for("document.querySelector('#overview-dish-count')?.textContent === '1197' && "
                            "window.NutriCampus?.state.busy === false", timeout=30)
            client.evaluate("""(() => {
              document.querySelector('.nav-item[data-view="plan"]').click();
              document.querySelector('#reset-conversation').click();
              const canteen = document.querySelector('#canteen-select');
              canteen.value = '家和堂';
              canteen.dispatchEvent(new Event('change', {bubbles:true}));
              document.querySelector('[data-budget="3000"]').click();
              document.querySelector('[data-taste="all"]').click();
              const strict = document.querySelector('#confirmed-ingredients-only');
              if (strict.checked) strict.click();
              window.__jointRequests = {};
              window.__jointRequestLog = [];
              const send = window.fetch.bind(window);
              window.fetch = async (url, options) => {
                const response = await send(url, options);
                const path = new URL(url, location.href).pathname;
                if (['/api/chat', '/api/plan'].includes(path)) {
                  window.__jointRequestLog.push(path);
                  window.__jointRequests[path] = [response.status, JSON.parse(options.body),
                                                  await response.clone().json()];
                }
                return response;
              };
              document.querySelector('[data-pref="noMeat"]').click();
            })()""")
            reference_request, reference = generate()
            assert reference_request["preference_basis"] == "reference", reference_request
            assert reference["status"] == "ok" and reference["preference_basis"] == "reference", reference
            screenshot("reference-form", "#results-section")
            chat_request, strict = submit("预算降到25元。")
            assert "preference_basis" not in chat_request and chat_request["prefs"] == ["noMeat"], chat_request
            assert strict["status"] == "infeasible" and strict["plans"] == [], strict
            assert strict["no_solution_reason"] == "ingredient_information", strict
            _, fallback_request, fallback = client.evaluate("window.__jointRequests['/api/plan']")
            assert fallback_request["preference_basis"] == "reference", fallback_request
            assert fallback_request["prefs"] == ["noMeat"] and fallback_request["budget_fen"] == 2500
            assert fallback["status"] == "ok" and fallback["preference_basis"] == "reference", fallback
            assert "按你选择的配料参考模式找到餐盘" in client.evaluate(
                "document.querySelector('#assistant-thread').innerText"
            )
            screenshot("strict-chat", "#assistant-thread")
            client.evaluate("document.querySelector('#confirmed-ingredients-only').click()")
            strict_request, strict_form = generate()
            assert "preference_basis" not in strict_request
            assert strict_form["no_solution_reason"] == "ingredient_information" and not strict_form["plans"]
            records["ingredient_filtering"] = {"form": reference["status"], "chat_http": 200,
                                                "chat": strict["status"], "strict_form": strict_form["status"]}
            client.evaluate("document.querySelector('[data-pref=\"noMeat\"]').click()")
            egg = "FOOD-20261202-0001"
            food = [row for row in menu if row["canteen"] == "家和堂"]
            vegetables = [row["id"] for row in food if row["category"] == "蔬菜"]
            noodles = [row["id"] for row in food if row["name"] == "南昌拌粉"]
            assert sorted(noodles) == ["FOOD-20261202-0012", "FOOD-20261202-0367"]
            records["swaps"] = {}
            for lock in noodles:
                client.evaluate("""(() => {
                  document.querySelector('#reset-conversation').click();
                  document.querySelector('[data-budget="3000"]').click();
                })()""")
                base = {"canteen": "家和堂", "budget_fen": 3000, "taste": "all", "prefs": []}
                initial = next([lock, egg, vegetable] for vegetable in vegetables
                               if core.validate_plan([lock, egg, vegetable], base, menu)["pass"])
                client.evaluate(f"window.NutriCampus.state.conditions.required_ids = {json.dumps(initial)}")
                _, seeded = generate()
                assert set(seeded["plans"][0]["ids"]) == set(initial), seeded
                for _ in initial:
                    client.evaluate("""document.querySelector('.lock-dish-button[aria-pressed="true"]').click()""")
                assert client.evaluate("window.NutriCampus.state.conditions.required_ids") == []
                first_request, first = submit("保留南昌拌粉，把煎蛋换成另一道配菜。")
                assert egg in first_request["excluded_ids"], first_request
                assert lock in first_request["recommendation_context"]["required_ids"], first_request
                client.wait_for("Boolean(document.querySelector('.swap-preview-card'))")
                screenshot(f"{lock}-preview", "#swap-preview")
                client.evaluate("document.querySelector('[data-swap-action=\"apply\"]').click()")
                applied = client.evaluate("window.NutriCampus.state.currentPlan")
                side = next(dish for dish in applied["items"] if dish["category"] == "配菜")
                plan_requests_before = client.evaluate(
                    "window.__jointRequestLog.filter(path => path === '/api/plan').length"
                )
                with patch("agents.workflow.ModelClient", RejectedReviewDouble):
                    second_request, second = submit(f"预算降到25元，把{side['name']}换成另一道配菜。")
                assert {egg, side["id"]}.issubset(second_request["excluded_ids"]), second_request
                assert (first["status"], first["backend"]) == ("ok", "cp_sat"), first
                assert (second["status"], second["mode"], second["backend"]) == ("degraded", "rule", "cp_sat"), second
                assert second.get("termination") == "optimal" and second["plans"], second
                assert any(
                    warning.startswith("模型解释未通过")
                    for warning in second.get("warnings", [])
                ), second
                assert any(
                    event["node"] == "Review" and event["status"] == "failed"
                    for event in second.get("events", [])
                ), second
                assert all("已按本轮确认条件复核" in plan["reason"] for plan in second["plans"])
                for result, budget, excluded in (
                    (first, 3000, {egg}), (second, 2500, set(second_request["excluded_ids"]))
                ):
                    confirmed = result["confirmed_conditions"]
                    assert confirmed["required_ids"] == [lock] and set(confirmed["excluded_ids"]) == excluded
                    assert confirmed["budget_fen"] == budget and confirmed["canteen"] == "家和堂"
                    for plan in result["plans"]:
                        assert not excluded.intersection(plan["ids"])
                        check = core.validate_plan(plan["ids"], confirmed, menu, required_ids=[lock])
                        assert check["pass"] and check["price_fen"] == plan["price_fen"] <= budget
                assert client.evaluate(
                    "window.__jointRequestLog.filter(path => path === '/api/plan').length"
                ) == plan_requests_before
                client.wait_for("Boolean(document.querySelector('.swap-preview-card.is-degraded'))")
                preview_text = client.evaluate("document.querySelector('#swap-preview').innerText")
                assert "Review 解释降级" in preview_text
                assert "模型解释未通过" in preview_text
                assert "不是完整的模型成功调用" in preview_text
                assert "求解达到时限" not in preview_text
                event_text = client.evaluate("document.querySelector('#events-list').innerText")
                assert "Review" in event_text and "FAILED" in event_text
                assert client.evaluate("document.querySelectorAll('[data-swap-plan-index]').length") == len(second["plans"])
                selected_index = 1 if len(second["plans"]) > 1 else 0
                client.evaluate(
                    f"document.querySelector('[data-swap-plan-index=\"{selected_index}\"]').click()"
                )
                assert client.evaluate("window.NutriCampus.state.preview.planIndex") == selected_index
                assert client.evaluate("window.NutriCampus.state.preview.afterPlan.ids") == second["plans"][selected_index]["ids"]
                screenshot(f"{lock}-review-degraded-preview", "#swap-preview")
                client.evaluate("document.querySelector('[data-swap-action=\"apply\"]').click()")
                assert client.evaluate("window.NutriCampus.state.conditions.budget_fen") == 2500
                selected_plan = client.evaluate("window.NutriCampus.state.currentPlan")
                assert selected_plan["ids"] == second["plans"][selected_index]["ids"]
                assert client.evaluate("window.NutriCampus.state.selectedPlanIndex") == selected_index
                assert not client.evaluate(
                    "window.__jointRequestLog.slice(-1)[0] === '/api/plan'"
                )
                assistant_text = client.evaluate("document.querySelector('#assistant-thread').innerText")
                assert "Review 解释生成失败" in assistant_text
                assert "这不是完整的 AI 调用成功" in assistant_text
                assert client.evaluate("[...document.querySelectorAll('.nutrition-value')].some(node => node.innerText.includes(' g'))")
                card_text = client.evaluate("document.querySelector('.plan-card').innerText")
                assert "Review 解释降级" in card_text and "时限内可行方案" not in card_text
                screenshot(f"{lock}-budget-and-nutrition", "#results-section")
                third_request, third = submit("换掉蔬菜，其他条件不变。")
                assert third_request["budget_fen"] == 2500 and third_request["canteen"] == "家和堂"
                assert third_request["recommendation_context"]["required_ids"] == [lock]
                assert set(second_request["excluded_ids"]).issubset(third_request["excluded_ids"])
                selected_vegetable = next(
                    item["id"] for item in selected_plan["items"] if item["category"] == "蔬菜"
                )
                assert selected_vegetable in third_request["excluded_ids"]
                assert third_request["previous_ids"] == selected_plan["ids"]
                assert any(
                    set(plan_ids) == set(second["plans"][selected_index]["ids"])
                    for plan_ids in third_request["recommendation_context"]["recent_plan_ids"]
                )
                if client.evaluate("Boolean(document.querySelector('.swap-preview-card'))"):
                    client.evaluate("document.querySelector('[data-swap-action=\"cancel\"]').click()")
                records["swaps"][lock] = {
                    "first_plan": first["plans"][0]["ids"],
                    "degraded_plans": [plan["ids"] for plan in second["plans"]],
                    "selected_degraded_plan": selected_plan["ids"],
                    "next_request": third_request,
                    "budget_fen": 2500,
                    "excluded": second["confirmed_conditions"]["excluded_ids"],
                    "third_status": third["status"],
                    "review_event": next(event for event in second["events"]
                                         if event["node"] == "Review" and event["status"] == "failed")
                }
            client.evaluate("document.querySelector('#reset-conversation').click()")
            assert client.evaluate("window.NutriCampus.state.recommendationHistory.length === 0 && "
                                   "window.NutriCampus.state.conditions.excluded_ids.length === 0 && "
                                   "window.NutriCampus.state.conditions.required_ids.length === 0")

            Handler.integrations = replace(original_integrations, agent=degraded_empty_agent)
            plan_count_before = client.evaluate(
                "window.__jointRequestLog.filter(path => path === '/api/plan').length"
            )
            _, degraded_empty = submit("换掉蔬菜。")
            assert (degraded_empty["status"], degraded_empty["plans"]) == ("degraded", []), degraded_empty
            assert client.evaluate(
                "window.__jointRequestLog.filter(path => path === '/api/plan').length"
            ) == plan_count_before
            client.wait_for("Boolean(document.querySelector('.degraded-empty'))")
            assert "未返回可用餐盘" in client.evaluate("document.querySelector('.degraded-empty').innerText")
            screenshot("degraded-empty", "#results-section")

            Handler.integrations = original_integrations
            _, clarification = submit("这次我也拿不准。")
            assert clarification["status"] == "needs_clarification" and not clarification["plans"], clarification
            assert "还需要确认条件" in client.evaluate("document.querySelector('#results-content').innerText")
            screenshot("needs-clarification", "#results-section")

            plan_count_before = client.evaluate(
                "window.__jointRequestLog.filter(path => path === '/api/plan').length"
            )
            _, infeasible = submit("预算降到1元。")
            assert infeasible["status"] == "infeasible" and not infeasible["plans"], infeasible
            assert client.evaluate(
                "window.__jointRequestLog.filter(path => path === '/api/plan').length"
            ) == plan_count_before
            assert client.evaluate("Boolean(document.querySelector('.infeasible-state'))")
            screenshot("chat-infeasible", "#results-section")

            Handler.integrations = replace(original_integrations, solver=feasible_timeout_solver)
            client.evaluate("document.querySelector('#reset-conversation').click()")
            client.evaluate("document.querySelector('[data-budget=\"3000\"]').click()")
            _, feasible_timeout = generate()
            assert (feasible_timeout["status"], feasible_timeout["backend"]) == ("degraded", "cp_sat"), feasible_timeout
            assert feasible_timeout["termination"] == "feasible_timeout" and feasible_timeout["plans"], feasible_timeout
            client.wait_for("Boolean(document.querySelector('.plan-card .plan-degraded.solver_timeout'))")
            timeout_text = client.evaluate("document.querySelector('.plan-card .plan-degraded').innerText")
            assert "时限内可行方案" in timeout_text and "Review 解释降级" not in timeout_text
            screenshot("solver-feasible-timeout", "#results-section")
            records["review_fallback"] = {
                "degraded_empty_http": 200, "degraded_empty": degraded_empty,
                "needs_clarification": clarification, "infeasible": infeasible
            }
            records["feasible_timeout"] = feasible_timeout

            Handler.integrations = original_integrations
            deadline_solver = partial(solve_budget, time_limit_s=0.000001)
            Handler.integrations = replace(original_integrations, solver=deadline_solver)
            client.evaluate("document.querySelector('#reset-conversation').click()")
            _, timeout = generate()
            assert (timeout["status"], timeout["backend"], timeout["plans"]) == ("degraded", "cp_sat", []), timeout
            assert client.evaluate("Boolean(document.querySelector('.degraded-empty'))")
            screenshot("solver-timeout", "#results-section")
            records["timeout"] = {"status": timeout["status"], "backend": timeout["backend"], "plans": []}
        finally:
            server.shutdown()
            thread.join()
    (EVIDENCE / "joint-campus-results.json").write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n",
                                                         encoding="utf-8")
    print(f"Joint campus acceptance: {json.dumps(records, ensure_ascii=False)}")


def run() -> None:
    edge = next((path for path in EDGE_CANDIDATES if path.is_file()), None)
    if edge is None:
        raise SystemExit("Microsoft Edge was not found; set up a Chromium browser to run this evidence test.")

    EVIDENCE.mkdir(exist_ok=True)
    api_port = free_port()
    debug_port = free_port()
    profile = Path(tempfile.mkdtemp(prefix="nutricampus-edge-"))
    campus_db = profile / "campus.sqlite3"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "services.api.campus_menu",
            "--menu",
            str(ROOT / "services" / "api" / "campus_data" / "zjut-20261202.csv"),
            "--sources",
            str(ROOT / "services" / "api" / "campus_data" / "zjut-20261202-sources.csv"),
            "--db",
            str(campus_db),
        ],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    api = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "services.api.server",
            "--port",
            str(api_port),
            "--web-dir",
            str(WEB),
            "--menu-mode",
            "campus",
        ],
        cwd=ROOT,
        env={
            **os.environ,
            "NUTRICAMPUS_OPTIMIZER_MODULE": "services.api.optimization",
            "NUTRICAMPUS_AGENT_MODULE": "agents",
            "NUTRICAMPUS_CAMPUS_DB": str(campus_db),
            "NUTRICAMPUS_MENU_MODE": "campus",
        },
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    edge_process = None
    client = None
    try:
        wait_for_json(f"http://127.0.0.1:{api_port}/api/status")
        edge_process = subprocess.Popen(
            [
                str(edge),
                "--headless",
                "--disable-gpu",
                "--no-sandbox",
                "--disable-gpu-sandbox",
                "--use-angle=swiftshader",
                "--enable-unsafe-swiftshader",
                "--disable-extensions",
                "--disable-component-update",
                "--disable-background-networking",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-features=msEdgeAADSSO,msEdgeIdentityFeatures,EdgeCollections,msEdgeWallet",
                f"--remote-debugging-port={debug_port}",
                f"--user-data-dir={profile}",
                f"http://127.0.0.1:{api_port}/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        pages = wait_for_json(f"http://127.0.0.1:{debug_port}/json")
        page = next(item for item in pages if item["type"] == "page" and item["url"].startswith("http://127.0.0.1"))
        client = CDP(page["webSocketDebuggerUrl"])
        client.call("Page.enable")
        client.call("Runtime.enable")
        client.call("Network.enable")
        client.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1440, "height": 1000, "deviceScaleFactor": 1, "mobile": False},
        )
        client.call("Page.navigate", {"url": page["url"]})
        client.wait_for("document.querySelector('#overview-dish-count')?.textContent === '1197'", timeout=30)
        assert "1197" in client.evaluate("document.querySelector('.overview-metrics').innerText")
        assert client.evaluate("window.NutriCampus.state.menuMeta.menu_mode === 'campus'")
        assert "浙江工业大学校园参考菜单" in client.evaluate("document.querySelector('#site-disclaimer-text').innerText")
        client.wait_for("Boolean(window.NutriCampus.state.currentPlan) && window.NutriCampus.state.busy === false", timeout=45)
        overview_width = client.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        assert overview_width <= 1440, f"desktop overview overflows: {overview_width}px"
        time.sleep(0.45)
        client.screenshot(EVIDENCE / "desktop-01-overview.png")
        client.evaluate("document.querySelector('.nav-item[data-view=\"plan\"]').click()")
        client.wait_for("Boolean(document.querySelector('.plan-card'))", timeout=20)
        assert "规则模式" in client.evaluate("document.querySelector('#service-pill').innerText")
        assert client.evaluate("document.querySelectorAll('.dish-row').length >= 1")
        time.sleep(0.4)
        client.screenshot(EVIDENCE / "desktop-02-workbench.png")
        client.evaluate("document.querySelector('.nav-item[data-view=\"decision\"]').click()")
        client.wait_for("document.querySelectorAll('.pipeline-stage').length === 7")
        client.wait_for("document.querySelectorAll('.pipeline-stage[data-state=\"completed\"]').length >= 2")
        pipeline_text = client.evaluate("document.querySelector('#decision-pipeline').innerText")
        assert "CP-SAT / 求解" in pipeline_text and "独立校验" in pipeline_text
        time.sleep(0.35)
        client.screenshot(EVIDENCE / "desktop-03-real-decision-pipeline.png", full_page=False)
        client.evaluate("document.querySelector('.nav-item[data-view=\"plan\"]').click()")

        parsed = json.loads(client.evaluate(
            """JSON.stringify((() => {
              const kept = window.NutriCampus.state.currentPlan.items[0].name;
              return window.NutriCampus.interpretRequest(
                `预算30元，不吃辣，保留${kept}，换一道鱼`,
                window.NutriCampus.state.currentPlan,
                window.NutriCampus.state.menu
              );
            })())"""
        ))
        assert parsed["updates"]["budget_fen"] == 3000
        assert parsed["updates"]["taste"] == "mild"
        assert parsed["preserveIds"]
        conflict = json.loads(client.evaluate(
            """JSON.stringify(window.NutriCampus.interpretRequest(
              '不吃肉但想吃鱼',
              window.NutriCampus.state.currentPlan,
              window.NutriCampus.state.menu
            ))"""
        ))
        assert conflict["conflicts"]
        canteen_intent = json.loads(client.evaluate(
            """JSON.stringify(window.NutriCampus.interpretRequest(
              '预算25元，去家和堂，口味不限',
              null,
              window.NutriCampus.state.menu
            ))"""
        ))
        assert canteen_intent["updates"]["canteen"] == "家和堂"
        budget_before_chat = client.evaluate("document.querySelector('#custom-budget').value")
        client.evaluate(
            """(() => {
              const kept = window.NutriCampus.state.currentPlan.items[0].name;
              const input = document.querySelector('#chat-input');
              input.value = `预算30元，不吃辣，保留${kept}，换掉配菜`;
              input.dispatchEvent(new Event('input', {bubbles: true}));
              document.querySelector('#chat-form').requestSubmit();
            })()"""
        )
        client.wait_for("Boolean(document.querySelector('.understanding-card'))", timeout=10)
        understanding_text = client.evaluate("document.querySelector('.understanding-card').innerText")
        assert "预算 ¥30" in understanding_text and "不吃辣" in understanding_text and "保留" in understanding_text
        client.wait_for(
            "!document.querySelector('#generate-button').classList.contains('is-loading')",
            timeout=25,
        )
        assert client.evaluate("document.querySelector('#custom-budget').value") == budget_before_chat
        if client.evaluate("Boolean(document.querySelector('.swap-preview-card'))"):
            preview_ids = client.evaluate("window.NutriCampus.state.preview.afterPlan.ids")
            assert any(item_id in preview_ids for item_id in parsed["preserveIds"])
            client.evaluate("document.querySelector('[data-swap-action=\"cancel\"]').click()")
        client.evaluate("document.querySelector('#assistant-thread').scrollIntoView({block:'center'})")
        time.sleep(0.25)
        client.screenshot(EVIDENCE / "desktop-03-ai-understanding.png", full_page=False)

        client.evaluate("document.querySelector('#confirmed-ingredients-only').checked = true")
        client.evaluate(
            "(() => { const canteen = document.querySelector('#canteen-select'); canteen.value = '家和堂'; canteen.dispatchEvent(new Event('change', {bubbles:true})); const budget = document.querySelector('#custom-budget'); budget.value = '30'; budget.dispatchEvent(new Event('input', {bubbles:true})); document.querySelector('[data-taste=\"all\"]').click(); document.querySelector('[data-pref=\"noMeat\"]').click(); document.querySelector('#generate-button').click(); })()"
        )
        client.wait_for("Boolean(document.querySelector('.infeasible-state[data-cause=\"ingredient_unknown\"]'))", timeout=30)
        ingredient_reason = client.evaluate("document.querySelector('#infeasible-reason').innerText")
        assert "配料标签不足" in client.evaluate("document.querySelector('.infeasible-state h3').innerText")
        assert "明确不含肉的有 0 道" in ingredient_reason and "提高预算无法解决" in ingredient_reason
        assert client.evaluate("!document.querySelector('[data-action=\"loosen-budget\"]')")
        assert client.evaluate("Boolean(document.querySelector('[data-action=\"clear-prefs\"]'))")
        client.evaluate("document.querySelector('.infeasible-state').scrollIntoView({block:'center'})")
        client.evaluate("document.querySelector('#toast-region').replaceChildren()")
        time.sleep(0.2)
        client.screenshot(EVIDENCE / "desktop-16-ingredient-no-solution.png", full_page=False)
        client.evaluate("document.querySelector('[data-action=\"clear-prefs\"]').click()")
        client.wait_for(
            "!document.querySelector('#generate-button').classList.contains('is-loading') && Boolean(document.querySelector('.plan-card'))",
            timeout=45,
        )
        client.evaluate("document.querySelector('[data-pref=\"noEgg\"]').click()")
        client.evaluate("document.querySelector('#generate-button').click()")
        client.wait_for("Boolean(document.querySelector('.infeasible-state[data-cause=\"ingredient_unknown\"]'))", timeout=30)
        assert "明确不含蛋的有 0 道" in client.evaluate("document.querySelector('#infeasible-reason').innerText")
        client.evaluate("document.querySelector('[data-action=\"clear-prefs\"]').click()")
        client.wait_for("window.NutriCampus.state.busy === false", timeout=45)
        client.evaluate("document.querySelector('[data-taste=\"all\"]').click()")
        client.evaluate(
            "(() => { const canteen = document.querySelector('#canteen-select'); canteen.value = ''; canteen.dispatchEvent(new Event('change', {bubbles:true})); })()"
        )

        client.evaluate(
            "(() => { const input = document.querySelector('#custom-budget'); input.value = '0.01'; input.dispatchEvent(new Event('input', {bubbles:true})); document.querySelector('#generate-button').click(); })()"
        )
        client.wait_for("Boolean(document.querySelector('.infeasible-state[data-cause=\"budget_too_low\"]'))", timeout=20)
        assert "预算低于" in client.evaluate("document.querySelector('.infeasible-state').innerText")
        client.evaluate("document.querySelector('#toast-region').replaceChildren()")
        client.screenshot(EVIDENCE / "desktop-03-infeasible.png")

        client.evaluate("document.querySelector('[data-taste=\"all\"]').click()")
        client.evaluate("document.querySelector('[data-goal=\"strength\"]').click()")
        client.evaluate("document.querySelector('[data-budget=\"2500\"]').click()")
        client.evaluate("document.querySelector('#generate-button').click()")
        try:
            client.wait_for(
                "!document.querySelector('#generate-button').classList.contains('is-loading') && Boolean(document.querySelector('.plan-card'))",
                timeout=45,
            )
        except TimeoutError:
            state = json.loads(client.evaluate("""JSON.stringify({
              busy: window.NutriCampus.state.busy,
              connection: window.NutriCampus.state.connection,
              result: window.NutriCampus.state.result?.status,
              button: document.querySelector('#generate-button').className,
              disabled: document.querySelector('#generate-button').disabled,
              results: document.querySelector('#results-content').innerText,
              toast: document.querySelector('#toast-region').innerText
            })"""))
            raise AssertionError(f"campus plan did not render: {state}")
        candidate_prices = client.evaluate(
            "[...document.querySelectorAll('.candidate-tab small')].map(node => node.innerText)"
        )
        assert len(candidate_prices) == 3 and all(price.startswith("¥") for price in candidate_prices)
        assert not client.evaluate("document.querySelector('#candidate-note').hidden")
        client.evaluate(
            "(() => { const input = document.querySelector('#chat-input'); input.value = '换掉配菜，想试试鱼'; input.dispatchEvent(new Event('input', {bubbles:true})); document.querySelector('#chat-form').requestSubmit(); })()"
        )
        client.wait_for("Boolean(document.querySelector('.swap-preview-card'))", timeout=45)
        preview_text = client.evaluate("document.querySelector('#swap-preview').innerText")
        assert "规则回退" in preview_text
        assert client.evaluate("document.querySelectorAll('.timeline-item').length >= 1")
        client.screenshot(EVIDENCE / "desktop-04-swap-preview.png")

        client.evaluate("document.querySelector('[data-swap-action=\"apply\"]').click()")
        client.evaluate(
            "(() => { const input = document.querySelector('#chat-input'); input.value = '蔬菜想换一种'; input.dispatchEvent(new Event('input', {bubbles:true})); document.querySelector('#chat-form').requestSubmit(); })()"
        )
        client.wait_for(
            "(() => { const card = document.querySelector('.swap-preview-card'); return Boolean(card && card.innerText.includes('换菜预览')); })()",
            timeout=45,
        )
        assert client.evaluate("document.querySelectorAll('#assistant-thread .message').length >= 5")
        client.evaluate("document.querySelector('[data-swap-action=\"apply\"]').click()")
        client.evaluate("document.querySelector('[data-action=\"save-plan\"]').click()")
        client.evaluate("document.querySelector('.nav-item[data-view=\"records\"]').click()")
        client.wait_for("Boolean(document.querySelector('.record-card'))")
        assert "本机保存" in client.evaluate("document.querySelector('.record-card').innerText")
        time.sleep(0.4)
        client.evaluate("document.querySelector('#toast-region').replaceChildren()")
        client.screenshot(EVIDENCE / "desktop-05-records.png")

        client.evaluate("document.querySelector('.nav-item[data-view=\"menu\"]').click()")
        client.wait_for("document.querySelectorAll('.menu-list-item').length > 0")
        time.sleep(0.35)
        desktop_width = client.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        assert desktop_width <= 1440, f"desktop document overflows: {desktop_width}px"
        assert "40 / 1197" in client.evaluate("document.querySelector('#menu-result-summary').innerText")
        client.screenshot(EVIDENCE / "desktop-06-menu.png", full_page=False)

        sample_name = client.evaluate("window.NutriCampus.state.menu[0].name")
        client.evaluate(
            f"(() => {{ const input = document.querySelector('#menu-search'); input.value = {json.dumps(sample_name, ensure_ascii=False)}; input.dispatchEvent(new Event('input', {{bubbles:true}})); }})()"
        )
        client.wait_for(
            f"[...document.querySelectorAll('.menu-list-item')].length > 0 && [...document.querySelectorAll('.menu-list-item')].every(node => node.innerText.includes({json.dumps(sample_name, ensure_ascii=False)}))"
        )
        floor_filter = json.loads(client.evaluate(
            """JSON.stringify((() => {
              const input = document.querySelector('#menu-search');
              input.value = '';
              input.dispatchEvent(new Event('input', {bubbles:true}));
              const sample = window.NutriCampus.state.menu.find(d =>
                window.NutriCampus.dishFloor(d) && d.reference_eligible
              );
              const canteen = document.querySelector('#menu-canteen');
              canteen.value = sample.canteen;
              canteen.dispatchEvent(new Event('change', {bubbles:true}));
              const floor = document.querySelector('#menu-floor');
              floor.value = window.NutriCampus.dishFloor(sample);
              floor.dispatchEvent(new Event('change', {bubbles:true}));
              const category = document.querySelector('#menu-category');
              category.value = sample.category;
              category.dispatchEvent(new Event('change', {bubbles:true}));
              return {canteen: sample.canteen, floor: window.NutriCampus.dishFloor(sample), category: sample.category};
            })())"""
        ))
        client.wait_for("document.querySelectorAll('.menu-list-item').length > 0")
        filtered = client.evaluate(
            "[...document.querySelectorAll('.menu-list-item')].map(node => node.innerText)"
        )
        assert filtered and all(
            floor_filter["canteen"] in text and floor_filter["floor"] in text and floor_filter["category"] in text
            for text in filtered
        )
        client.screenshot(EVIDENCE / "desktop-11-menu-filtered.png", full_page=False)
        client.evaluate(
            "document.querySelector('#menu-clear-filters').click()"
        )
        client.wait_for("document.querySelectorAll('.menu-list-item').length === 40")

        client.evaluate("document.querySelector('.nav-item[data-view=\"plan\"]').click()")
        client.evaluate("document.querySelector('#reset-conversation').click()")
        client.evaluate(
            """(() => {
              const canteen = document.querySelector('#canteen-select');
              canteen.value = '家和堂';
              canteen.dispatchEvent(new Event('change', {bubbles:true}));
              document.querySelector('[data-budget="3000"]').click();
              document.querySelector('[data-taste="all"]').click();
              document.querySelector('[data-goal="balanced"]').click();
              document.querySelectorAll('[data-pref][aria-pressed="true"]').forEach(button => button.click());
              const strict = document.querySelector('#confirmed-ingredients-only');
              if (strict.checked) {
                strict.checked = false;
                strict.dispatchEvent(new Event('change', {bubbles:true}));
              }
              window.__recommendationRequests = [];
              window.__recommendationResponses = [];
              window.__recommendationOriginalFetch = window.fetch.bind(window);
              window.fetch = async (url, options = {}) => {
                const response = await window.__recommendationOriginalFetch(url, options);
                if (String(url).endsWith('/api/plan')) {
                  try {
                    window.__recommendationRequests.push(JSON.parse(options.body));
                    window.__recommendationResponses.push(await response.clone().json());
                  } catch {}
                }
                return response;
              };
            })()"""
        )
        five_round_screenshots = []
        for round_index in range(1, 6):
            client.evaluate("document.querySelector('#generate-button').click()")
            client.wait_for(
                f"window.__recommendationResponses.length >= {round_index} && window.NutriCampus.state.busy === false && Boolean(document.querySelector('.plan-card'))",
                timeout=60,
            )
            client.evaluate(
                "document.querySelector('#toast-region').replaceChildren(); document.querySelector('#results-section').scrollIntoView({block:'start'})"
            )
            time.sleep(0.2)
            screenshot_name = f"desktop-20-recommendation-round-{round_index}.png"
            client.screenshot(EVIDENCE / screenshot_name, full_page=False)
            five_round_screenshots.append(screenshot_name)

        five_requests = client.evaluate("window.__recommendationRequests")
        five_responses = client.evaluate("window.__recommendationResponses")
        assert len(five_requests) == 5 and len(five_responses) == 5
        assert five_requests[0]["recommendation_context"]["recent_plan_ids"] == []
        for index, request in enumerate(five_requests):
            context = request["recommendation_context"]
            assert request["budget_fen"] == 3000
            assert request["canteen"] == "家和堂"
            assert request["prefs"] == []
            assert request["taste"] == "all"
            assert context["required_ids"] == []
            expected_history = sum(len(item["plans"]) for item in five_responses[:index])
            assert len(context["recent_plan_ids"]) == min(expected_history, 20)
        assert all(response["status"] == "ok" for response in five_responses)
        assert all(response.get("backend") == "cp_sat" for response in five_responses), [
            (response.get("backend"), response.get("events")) for response in five_responses
        ]
        assert all(any("cp_sat" in event.get("detail", "") for event in response.get("events", []))
                   for response in five_responses)
        first_combinations = [
            tuple(sorted(item["name"] for item in response["plans"][0]["items"]))
            for response in five_responses
        ]
        assert len(set(first_combinations)) == 5, first_combinations
        assert all(response.get("policy") == "budget_first_v2" for response in five_responses)
        for response in five_responses:
            prices = [plan["price_fen"] for plan in response["plans"]]
            if len(prices) > 1:
                assert prices[-1] <= min(prices[:-1]), prices
        rendered_prices = json.loads(client.evaluate(
            "JSON.stringify([...document.querySelectorAll('.candidate-tab small')].map(node => Number(node.innerText.replace('¥','')) * 100))"
        ))
        assert rendered_prices == [plan["price_fen"] for plan in five_responses[-1]["plans"]]
        assert "前两个候选" in client.evaluate("document.querySelector('#candidate-note').innerText")

        locked_id = five_responses[-1]["plans"][0]["items"][0]["id"]
        client.evaluate(
            f"""(() => {{
              const button = document.querySelector('.dish-row[data-dish-id={json.dumps(locked_id)}] .lock-dish-button');
              if (!button) throw new Error('lock button missing');
              button.click();
            }})()"""
        )
        locked_state = json.loads(client.evaluate("""JSON.stringify({
          required: window.NutriCampus.state.conditions.required_ids,
          summary: document.querySelector('#condition-summary').innerText
        })"""))
        assert locked_id in locked_state["required"]
        assert "锁定" in locked_state["summary"]
        locked_requests_before = len(five_requests)
        locked_responses = []
        for round_index in range(2):
            client.evaluate("document.querySelector('#generate-button').click()")
            client.wait_for(
                f"window.__recommendationResponses.length >= {locked_requests_before + round_index + 1} && window.NutriCampus.state.busy === false && Boolean(document.querySelector('.plan-card'))",
                timeout=60,
            )
            locked_responses.append(client.evaluate(
                f"window.__recommendationResponses[{locked_requests_before + round_index}]"
            ))
        locked_requests = client.evaluate(
            f"window.__recommendationRequests.slice({locked_requests_before})"
        )
        assert len(locked_requests) == 2
        for request in locked_requests:
            assert request["recommendation_context"]["required_ids"] == [locked_id]
        for response in locked_responses:
            assert all(locked_id in plan["ids"] for plan in response["plans"])
        assert client.evaluate(
            f"[...document.querySelectorAll('.lock-dish-button[aria-pressed=\"true\"]')].some(button => button.closest('.dish-row').dataset.dishId === {json.dumps(locked_id)})"
        )
        client.evaluate(
            "document.querySelector('#toast-region').replaceChildren(); document.querySelector('#results-section').scrollIntoView({block:'start'})"
        )
        time.sleep(0.2)
        client.screenshot(EVIDENCE / "desktop-26-locked-dish.png", full_page=False)
        client.evaluate(
            f"document.querySelector('.dish-row[data-dish-id={json.dumps(locked_id)}] .lock-dish-button').click()"
        )
        assert client.evaluate("window.NutriCampus.state.conditions.required_ids") == []
        client.evaluate(
            f"document.querySelector('.dish-row[data-dish-id={json.dumps(locked_id)}] .lock-dish-button').click()"
        )
        assert client.evaluate("window.NutriCampus.state.conditions.required_ids") == [locked_id]

        chat_requests_before = client.evaluate("window.__recommendationRequests.length")
        client.evaluate(
            """(() => {
              window.__recommendationChatBodies = [];
              window.__recommendationChatUnderlying = window.fetch.bind(window);
              window.fetch = async (url, options = {}) => {
                if (!String(url).endsWith('/api/chat')) {
                  return window.__recommendationChatUnderlying(url, options);
                }
                const body = JSON.parse(options.body);
                window.__recommendationChatBodies.push(body);
                const before = window.NutriCampus.state.currentPlan;
                const requiredIds = body.recommendation_context.required_ids;
                const protectedItem = before.items.find(item => requiredIds.includes(item.id));
                const targetCategory = before.items.find(item =>
                  item.category === '蔬菜' && !requiredIds.includes(item.id)
                )?.category || before.items.find(item =>
                  item.category === '配菜' && !requiredIds.includes(item.id)
                )?.category;
                const retained = before.items.filter(item => item.category !== targetCategory);
                const retainedPrice = retained.reduce((sum, item) => sum + item.price_fen, 0);
                const replacement = window.NutriCampus.state.menu.find(item =>
                  item.reference_eligible === true &&
                  item.category === targetCategory &&
                  item.canteen === body.canteen &&
                  !(body.excluded_ids || []).includes(item.id) &&
                  !before.ids.includes(item.id) &&
                  retainedPrice + item.price_fen <= body.budget_fen
                );
                const items = before.items.map(item => item.category === targetCategory ? replacement : item);
                const plan = {
                  ...before,
                  ids: items.map(item => item.id),
                  items,
                  price_fen: items.reduce((sum, item) => sum + item.price_fen, 0),
                  title: items.map(item => item.name).join(' · '),
                  reason: '显式模型替身：保留锁定菜品并执行一次定向换菜。'
                };
                return new Response(JSON.stringify({
                  status: 'ok', mode: 'live_model', policy: 'budget_first_v2',
                  plans: [plan], warnings: [],
                  confirmed_conditions: {
                    budget_fen: body.budget_fen,
                    canteen: body.canteen,
                    taste: body.taste,
                    goal: body.goal,
                    prefs: body.prefs,
                    excluded_ids: body.excluded_ids,
                    required_ids: body.recommendation_context.required_ids
                  },
                  events: [
                    {node: 'Supervisor', status: 'completed', detail: '模型替身：确认保留与排除条件'},
                    {node: 'Planning', status: 'completed', detail: '模型替身：调用真实 Plan 工具'},
                    {node: 'validate', status: 'completed', detail: '模型替身：复核餐盘'}
                  ]
                }), {status: 200, headers: {'Content-Type': 'application/json'}});
              };
              const locked = window.NutriCampus.state.currentPlan.items.find(
                item => window.NutriCampus.state.conditions.required_ids.includes(item.id)
              );
              const input = document.querySelector('#chat-input');
              input.value = `保留${locked.name}，换掉蔬菜`;
              input.dispatchEvent(new Event('input', {bubbles:true}));
              document.querySelector('#chat-form').requestSubmit();
            })()"""
        )
        client.wait_for("Boolean(document.querySelector('.swap-preview-card'))", timeout=20)
        chat_body = client.evaluate("window.__recommendationChatBodies[0]")
        assert chat_body["budget_fen"] == 3000
        assert chat_body["canteen"] == "家和堂"
        assert chat_body["recommendation_context"]["required_ids"] == [locked_id]
        client.evaluate("document.querySelector('[data-swap-action=\"apply\"]').click()")
        ai_state = json.loads(client.evaluate("""JSON.stringify({
          budget: window.NutriCampus.state.conditions.budget_fen,
          canteen: window.NutriCampus.state.conditions.canteen,
          required: window.NutriCampus.state.conditions.required_ids,
          excluded: window.NutriCampus.state.conditions.excluded_ids,
          previous: window.NutriCampus.state.conditions.previous_ids,
          current: window.NutriCampus.state.currentPlan.ids
        })"""))
        assert ai_state["budget"] == 3000 and ai_state["canteen"] == "家和堂"
        assert ai_state["required"] == [locked_id]
        assert ai_state["previous"] == ai_state["current"]
        client.evaluate("document.querySelector('#generate-button').click()")
        client.wait_for(
            f"window.__recommendationRequests.length >= {chat_requests_before + 1} && window.NutriCampus.state.busy === false",
            timeout=60,
        )
        inherited_request = client.evaluate(f"window.__recommendationRequests[{chat_requests_before}]")
        assert inherited_request["budget_fen"] == 3000
        assert inherited_request["canteen"] == "家和堂"
        assert inherited_request["recommendation_context"]["required_ids"] == [locked_id]
        assert all(item_id in inherited_request["excluded_ids"] for item_id in ai_state["excluded"])
        assert inherited_request["previous_ids"] == ai_state["current"]
        null_before = json.loads(client.evaluate("""JSON.stringify({
          budget: window.NutriCampus.state.conditions.budget_fen,
          canteen: window.NutriCampus.state.conditions.canteen,
          prefs: window.NutriCampus.state.conditions.prefs,
          required: window.NutriCampus.state.conditions.required_ids
        })"""))
        client.evaluate(
            """(() => {
              const underlying = window.fetch.bind(window);
              window.__nullConditionFetch = underlying;
              window.fetch = async (url, options = {}) => {
                const response = await underlying(url, options);
                if (!String(url).endsWith('/api/plan')) return response;
                const data = await response.json();
                data.confirmed_conditions = null;
                return new Response(JSON.stringify(data), {status: 200, headers: {'Content-Type': 'application/json'}});
              };
              document.querySelector('#generate-button').click();
            })()"""
        )
        client.wait_for("window.NutriCampus.state.busy === false", timeout=60)
        null_after = json.loads(client.evaluate("""JSON.stringify({
          budget: window.NutriCampus.state.conditions.budget_fen,
          canteen: window.NutriCampus.state.conditions.canteen,
          prefs: window.NutriCampus.state.conditions.prefs,
          required: window.NutriCampus.state.conditions.required_ids
        })"""))
        assert null_after == null_before
        client.evaluate("window.fetch = window.__recommendationOriginalFetch")

        client.evaluate("document.querySelector('#reset-conversation').click()")
        reset_state = json.loads(client.evaluate("""JSON.stringify({
          history: window.NutriCampus.state.recommendationHistory,
          previous: window.NutriCampus.state.conditions.previous_ids,
          excluded: window.NutriCampus.state.conditions.excluded_ids,
          required: window.NutriCampus.state.conditions.required_ids,
          budget: window.NutriCampus.state.conditions.budget_fen,
          canteen: window.NutriCampus.state.conditions.canteen,
          prefs: window.NutriCampus.state.conditions.prefs
        })"""))
        assert reset_state["history"] == [] and reset_state["previous"] == []
        assert reset_state["excluded"] == [] and reset_state["required"] == []
        assert reset_state["budget"] == 3000 and reset_state["canteen"] == "家和堂"

        boundary_plan = five_responses[0]["plans"][0]
        client.evaluate(
            f"""(() => {{
              window.__boundaryPlan = {json.dumps(boundary_plan, ensure_ascii=False)};
              window.__boundaryRequests = [];
              window.__boundaryUnderlying = window.fetch.bind(window);
              window.fetch = async (url, options = {{}}) => {{
                if (!String(url).endsWith('/api/plan')) return window.__boundaryUnderlying(url, options);
                const body = JSON.parse(options.body);
                window.__boundaryRequests.push(body);
                const plan = structuredClone(window.__boundaryPlan);
                return new Response(JSON.stringify({{
                  status: 'ok', mode: 'rule', policy: 'budget_first_v2',
                  backend: 'test_double', recent_plate_count: body.recommendation_context.recent_plan_ids.length,
                  plans: [plan, structuredClone(plan), structuredClone(plan)], warnings: [],
                  confirmed_conditions: {{
                    budget_fen: body.budget_fen, canteen: body.canteen, taste: body.taste,
                    goal: body.goal, prefs: body.prefs, excluded_ids: body.excluded_ids,
                    required_ids: body.recommendation_context.required_ids
                  }},
                  events: [{{node: 'solve', status: 'completed', detail: '显式边界测试替身'}}]
                }}), {{status: 200, headers: {{'Content-Type': 'application/json'}}}});
              }};
            }})()"""
        )
        for round_index in range(8):
            client.evaluate("document.querySelector('#generate-button').click()")
            client.wait_for(
                f"window.__boundaryRequests.length >= {round_index + 1} && window.NutriCampus.state.busy === false && Boolean(document.querySelector('.plan-card'))",
                timeout=15,
            )
        boundary_requests = client.evaluate("window.__boundaryRequests")
        assert len(boundary_requests[0]["recommendation_context"]["recent_plan_ids"]) == 0
        assert len(boundary_requests[-1]["recommendation_context"]["recent_plan_ids"]) == 20
        assert len(client.evaluate("window.NutriCampus.state.recommendationHistory")) == 20
        client.evaluate(
            "document.querySelector('#toast-region').replaceChildren(); document.querySelector('#results-section').scrollIntoView({block:'start'})"
        )
        time.sleep(0.2)
        client.screenshot(EVIDENCE / "desktop-27-history-boundary.png", full_page=False)

        client.evaluate("document.querySelector('[data-budget=\"1500\"]').click()")
        assert client.evaluate("window.NutriCampus.state.recommendationHistory.length") == 0
        client.evaluate(
            """(() => {
              window.__latePlanUnderlying = window.fetch.bind(window);
              window.__latePlanRequests = [];
              window.fetch = async (url, options = {}) => {
                if (!String(url).endsWith('/api/plan')) return window.__latePlanUnderlying(url, options);
                const body = JSON.parse(options.body);
                window.__latePlanRequests.push(body);
                await new Promise(resolve => setTimeout(resolve, 450));
                const plan = structuredClone(window.__boundaryPlan);
                return new Response(JSON.stringify({
                  status: 'ok', mode: 'rule', plans: [plan], warnings: [],
                  confirmed_conditions: {
                    budget_fen: body.budget_fen, canteen: body.canteen, taste: body.taste,
                    goal: body.goal, prefs: body.prefs, excluded_ids: body.excluded_ids,
                    required_ids: body.recommendation_context.required_ids
                  },
                  events: []
                }), {status: 200, headers: {'Content-Type': 'application/json'}});
              };
              document.querySelector('#generate-button').click();
            })()"""
        )
        client.wait_for("window.__latePlanRequests.length === 1", timeout=5)
        client.evaluate("document.querySelector('#reset-conversation').click()")
        time.sleep(0.65)
        late_state = json.loads(client.evaluate("""JSON.stringify({
          history: window.NutriCampus.state.recommendationHistory,
          previous: window.NutriCampus.state.conditions.previous_ids,
          current: window.NutriCampus.state.currentPlan,
          result: window.NutriCampus.state.result
        })"""))
        assert late_state["history"] == [] and late_state["previous"] == []
        assert late_state["current"] is None and late_state["result"] is None
        client.evaluate("window.fetch = window.__recommendationOriginalFetch")
        (EVIDENCE / "recommendation-context-results.json").write_text(json.dumps({
            "five_rounds": {
                "requests": five_requests,
                "responses": five_responses,
                "first_combinations": first_combinations,
                "screenshots": five_round_screenshots
            },
            "locked_dish": {"id": locked_id, "requests": locked_requests, "responses": locked_responses},
            "ai_swap": {"request": chat_body, "applied_state": ai_state, "next_request": inherited_request},
            "session_reset": reset_state,
            "history_boundary": {
                "request_count": len(boundary_requests),
                "final_history_length": len(boundary_requests[-1]["recommendation_context"]["recent_plan_ids"]),
                "late_response_state": late_state
            }
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        client.evaluate("document.querySelector('#generate-button').click()")
        client.wait_for(
            "window.NutriCampus.state.busy === false && Boolean(window.NutriCampus.state.currentPlan)",
            timeout=60,
        )
        first_plan_ids = client.evaluate("window.NutriCampus.state.currentPlan.ids")
        test_canteen = client.evaluate("window.NutriCampus.state.currentPlan.items[0].canteen")
        assert first_plan_ids and test_canteen
        first_text = f"预算15元，还是在{test_canteen}，不吃蛋，换掉配菜"
        client.evaluate(
            f"""(() => {{
              window.__task011OriginalFetch = window.fetch.bind(window);
              window.__task011ChatBodies = [];
              window.fetch = async (url, options = {{}}) => {{
                if (String(url).endsWith('/api/chat')) {{
                  const body = JSON.parse(options.body);
                  window.__task011ChatBodies.push(body);
                  const before = window.NutriCampus.state.currentPlan;
                  const category = body.text.includes('蔬菜') ? '蔬菜' : '配菜';
                  const retained = before.items.filter(d => d.category !== category);
                  const retainedPrice = retained.reduce((sum, d) => sum + d.price_fen, 0);
                  const replacement = window.NutriCampus.state.menu.find(d =>
                    d.reference_eligible === true && d.category === category &&
                    d.canteen === body.canteen && !before.ids.includes(d.id) &&
                    !(body.excluded_ids || []).includes(d.id) &&
                    retainedPrice + d.price_fen <= body.budget_fen
                  );
                  const items = before.items.map(d => d.category === category ? replacement : d);
                  const plan = {{
                    ...before,
                    ids: items.map(d => d.id),
                    items,
                    price_fen: items.reduce((sum, d) => sum + d.price_fen, 0),
                    title: items.map(d => d.name).join(' · '),
                    reason: '显式测试替身：模拟服务端已确认的多轮换菜。'
                  }};
                  return new Response(JSON.stringify({{
                    status: 'ok', mode: 'live_model', plans: [plan], warnings: [],
                    citations: [{{title: '膳食指南测试引用', source: 'test-double-only'}}],
                    confirmed_conditions: {{
                      budget_fen: body.budget_fen, canteen: body.canteen,
                      taste: body.taste, goal: body.goal, prefs: body.prefs,
                      excluded_ids: body.excluded_ids, previous_ids: plan.ids
                    }},
                    events: [
                      {{node: 'Supervisor', status: 'completed', detail: '测试替身：确认本轮条件'}},
                      {{node: 'Planning', status: 'completed', detail: '测试替身：调用配餐工具'}},
                      {{node: 'validate', status: 'completed', detail: '测试替身：独立复核'}}
                    ]
                  }}), {{status: 200, headers: {{'Content-Type': 'application/json'}}}});
                }}
                return window.__task011OriginalFetch(url, options);
              }};
              const input = document.querySelector('#chat-input');
              input.value = {json.dumps(first_text, ensure_ascii=False)};
              input.dispatchEvent(new Event('input', {{bubbles: true}}));
              document.querySelector('#chat-form').requestSubmit();
            }})()"""
        )
        client.wait_for("Boolean(document.querySelector('.swap-preview-card'))", timeout=15)
        first_request = client.evaluate("window.__task011ChatBodies[0]")
        assert first_request["budget_fen"] == 1500
        assert first_request["canteen"] == test_canteen
        assert "noEgg" in first_request["prefs"]
        assert "preference_basis" not in first_request, first_request
        assert first_request["excluded_ids"]
        first_removed = client.evaluate("window.NutriCampus.state.preview.removed.map(d => d.id)")
        assert first_removed and all(item_id in first_request["excluded_ids"] for item_id in first_removed)
        client.evaluate("document.querySelector('[data-swap-action=\"apply\"]').click()")
        first_state = json.loads(client.evaluate("""JSON.stringify({
          budget: window.NutriCampus.state.conditions.budget_fen,
          canteen: window.NutriCampus.state.conditions.canteen,
          prefs: window.NutriCampus.state.conditions.prefs,
          previous: window.NutriCampus.state.conditions.previous_ids,
          excluded: window.NutriCampus.state.conditions.excluded_ids,
          current: window.NutriCampus.state.currentPlan.ids
        })"""))
        assert first_state["budget"] == 1500
        assert first_state["canteen"] == test_canteen
        assert "noEgg" in first_state["prefs"]
        assert first_state["previous"] == first_state["current"]
        assert all(item_id in first_state["excluded"] for item_id in first_removed)

        client.evaluate(
            "(() => { const input = document.querySelector('#chat-input'); input.value = '换掉蔬菜，其他条件不变'; input.dispatchEvent(new Event('input', {bubbles:true})); document.querySelector('#chat-form').requestSubmit(); })()"
        )
        client.wait_for("Boolean(document.querySelector('.swap-preview-card'))", timeout=15)
        second_request = client.evaluate("window.__task011ChatBodies[1]")
        assert second_request["budget_fen"] == 1500
        assert second_request["canteen"] == test_canteen
        assert "noEgg" in second_request["prefs"]
        assert all(item_id in second_request["excluded_ids"] for item_id in first_removed)
        assert set(second_request["previous_ids"]) == set(first_state["current"])
        second_removed = client.evaluate("window.NutriCampus.state.preview.removed.map(d => d.id)")
        assert second_removed and all(item_id in second_request["excluded_ids"] for item_id in second_removed)
        client.evaluate("document.querySelector('[data-swap-action=\"apply\"]').click()")
        second_state = json.loads(client.evaluate("""JSON.stringify({
          previous: window.NutriCampus.state.conditions.previous_ids,
          excluded: window.NutriCampus.state.conditions.excluded_ids,
          current: window.NutriCampus.state.currentPlan.ids
        })"""))
        assert second_state["previous"] == second_state["current"]
        assert all(item_id in second_state["excluded"] for item_id in first_removed + second_removed)
        assert not set(first_removed) & set(second_state["current"])

        client.evaluate("document.querySelector('.nav-item[data-view=\"decision\"]').click()")
        client.wait_for("document.querySelectorAll('.pipeline-stage[data-state=\"completed\"]').length >= 2")
        assert "Supervisor" in client.evaluate("document.querySelector('#decision-events').innerText")
        assert "膳食指南测试引用" in client.evaluate("document.querySelector('#decision-facts').innerText")
        knowledge_question = "校园日常饮食为什么强调食物多样？"
        client.evaluate(
            f"(() => {{ const input = document.querySelector('#knowledge-question'); input.value = {json.dumps(knowledge_question, ensure_ascii=False)}; document.querySelector('#knowledge-form').requestSubmit(); }})()"
        )
        client.wait_for("!document.querySelector('#knowledge-submit').disabled && document.querySelector('#knowledge-result').innerText.length > 0", timeout=20)
        knowledge_text = client.evaluate("document.querySelector('#knowledge-result').innerText")
        assert "离线资料摘录" in knowledge_text, knowledge_text
        assert client.evaluate("document.querySelectorAll('#knowledge-sources a').length >= 1")
        time.sleep(0.35)
        client.screenshot(EVIDENCE / "desktop-13-agent-decision-lab.png", full_page=False)

        client.evaluate("document.querySelector('.nav-item[data-view=\"plan\"]').click()")
        before_knowledge = client.evaluate("JSON.stringify(window.NutriCampus.state.currentPlan.ids)")
        chat_count = client.evaluate("window.__task011ChatBodies.length")
        client.evaluate("""(() => {
            const input = document.querySelector('#chat-input');
            document.querySelector('[data-current-budget]').click();
            if (!input.value.startsWith('预算15元')) throw Error(input.value);
            document.querySelector('[data-prompt="校园日常饮食为什么强调食物多样？"]').click();
            document.querySelector('#chat-form').requestSubmit();
        })()""")
        client.wait_for("Boolean(document.querySelector('#assistant-thread .message-assistant ul a'))", timeout=20)
        assert client.evaluate("window.__task011ChatBodies.length") == chat_count
        assert client.evaluate("JSON.stringify(window.NutriCampus.state.currentPlan.ids)") == before_knowledge
        assert client.evaluate("!document.querySelector('.swap-preview-card')")
        client.evaluate("""(() => {
            document.querySelector('#chat-input').value = '什么是高蛋白食物？';
            document.querySelector('#chat-form').requestSubmit();
        })()""")
        client.wait_for("window.NutriCampus.state.busy === false && document.querySelector('#assistant-thread').innerText.includes('什么是高蛋白食物？')")
        assert client.evaluate("window.__task011ChatBodies.length") == chat_count
        assert client.evaluate("JSON.stringify(window.NutriCampus.state.currentPlan.ids)") == before_knowledge
        locked_in_chat = client.evaluate("""(() => {
            const dish = window.NutriCampus.state.currentPlan.items[0];
            document.querySelector('#chat-input').value = '保留' + dish.name;
            document.querySelector('#chat-form').requestSubmit();
            return dish.id;
        })()""")
        assert client.evaluate("window.NutriCampus.state.conditions.required_ids") == [locked_in_chat]
        assert client.evaluate("window.__task011ChatBodies.length") == chat_count
        assert client.evaluate("JSON.stringify(window.NutriCampus.state.currentPlan.ids)") == before_knowledge
        assert client.evaluate("!document.querySelector('.swap-preview-card')")
        client.evaluate("""document.querySelector('[data-action="toggle-required"]').click()""")
        assert not client.evaluate("window.NutriCampus.state.conditions.required_ids")

        client.evaluate("""(() => {
            const underlying = window.fetch.bind(window);
            window.__referencePlanRequests = [];
            window.fetch = async (url, options = {}) => {
              if (String(url).endsWith('/api/chat')) {
                const body = JSON.parse(options.body);
                const { budget_fen, canteen, taste, goal, prefs, excluded_ids } = body;
                return new Response(JSON.stringify({
                  status: 'infeasible', mode: 'rule', plans: [], events: [], warnings: [],
                  no_solution_reason: 'ingredient_information',
                  confirmed_conditions: { budget_fen, canteen, taste, goal, prefs, excluded_ids,
                    required_ids: body.recommendation_context.required_ids }
                }), { headers: { 'Content-Type': 'application/json' } });
              }
              if (String(url).endsWith('/api/plan')) {
                window.__referencePlanRequests.push(JSON.parse(options.body));
              }
              return underlying(url, options);
            };
            document.querySelector('[data-current-budget]').click();
            document.querySelector('#chat-form').requestSubmit();
        })()""")
        client.wait_for("document.querySelector('#assistant-thread').innerText.includes('已按你选择的配料参考模式找到餐盘')", timeout=20)
        reference_request = client.evaluate("window.__referencePlanRequests[0]")
        assert reference_request["preference_basis"] == "reference" and "noEgg" in reference_request["prefs"]
        assert reference_request["budget_fen"] == 1500
        excluded_in_reference_swap = client.evaluate("""(() => {
            const items = window.NutriCampus.state.currentPlan.items;
            const dish = items.find(item => item.category === '配菜') || items[0];
            document.querySelector('#chat-input').value = '换掉' + dish.name;
            document.querySelector('#chat-form').requestSubmit();
            return dish.id;
        })()""")
        client.wait_for("Boolean(document.querySelector('.swap-preview-card'))", timeout=20)
        swap_request = client.evaluate("window.__referencePlanRequests[1]")
        assert swap_request["prefs"] == reference_request["prefs"]
        assert swap_request["budget_fen"] == 1500
        assert excluded_in_reference_swap in swap_request["excluded_ids"]
        assert excluded_in_reference_swap not in client.evaluate("window.NutriCampus.state.preview.afterPlan.ids")
        client.evaluate("document.querySelector('[data-swap-action=\"apply\"]').click()")
        assert excluded_in_reference_swap not in client.evaluate("window.NutriCampus.state.currentPlan.ids")
        client.evaluate("""(() => {
            document.querySelector('#confirmed-ingredients-only').click();
            document.querySelector('[data-current-budget]').click();
            document.querySelector('#chat-form').requestSubmit();
        })()""")
        client.wait_for("window.NutriCampus.state.busy === false", timeout=20)
        assert client.evaluate("window.__referencePlanRequests.length") == 2
        client.evaluate("document.querySelector('#confirmed-ingredients-only').click()")
        client.evaluate(
            """(() => {
              const underlying = window.fetch.bind(window);
              window.__dialogueDelayedFetch = underlying;
              window.fetch = async (url, options = {}) => {
                if (String(url).endsWith('/api/chat')) {
                  await new Promise(resolve => setTimeout(resolve, 450));
                }
                return underlying(url, options);
              };
              const input = document.querySelector('#chat-input');
              input.value = '换掉配菜';
              input.dispatchEvent(new Event('input', {bubbles:true}));
              document.querySelector('#chat-form').requestSubmit();
              setTimeout(() => document.querySelector('#reset-conversation').click(), 30);
            })()"""
        )
        client.wait_for("document.querySelector('#assistant-thread').innerText.includes('新会话已开始')", timeout=5)
        time.sleep(0.6)
        reset_state = json.loads(client.evaluate("""JSON.stringify({
          previous: window.NutriCampus.state.conditions.previous_ids,
          excluded: window.NutriCampus.state.conditions.excluded_ids,
          current: window.NutriCampus.state.currentPlan,
          result: window.NutriCampus.state.result,
          preview: window.NutriCampus.state.preview,
          budget: window.NutriCampus.state.conditions.budget_fen,
          canteen: window.NutriCampus.state.conditions.canteen,
          prefs: window.NutriCampus.state.conditions.prefs
        })"""))
        assert reset_state["previous"] == [] and reset_state["excluded"] == []
        assert reset_state["current"] is None and reset_state["result"] is None
        assert reset_state["preview"] is None
        assert reset_state["budget"] == 1500 and reset_state["canteen"] == test_canteen
        assert "新会话已开始" in client.evaluate("document.querySelector('#assistant-thread').innerText")
        assert not client.evaluate("Boolean(document.querySelector('.swap-preview-card'))")
        client.evaluate("window.fetch = window.__task011OriginalFetch")

        client.evaluate(
            f"""(() => {{
              window.__timeoutFetch = window.fetch.bind(window);
              window.fetch = async (url, options = {{}}) => {{
                if (String(url).endsWith('/api/plan')) {{
                  const body = JSON.parse(options.body);
                  const row = window.NutriCampus.state.menu.find(d =>
                    d.reference_eligible === true && d.price_fen <= body.budget_fen
                  ) || window.NutriCampus.state.menu[0];
                  return new Response(JSON.stringify({{
                    status: 'degraded', mode: 'rule', warnings: ['优化达到时限；现有方案已校验，但未完成最优性证明。'],
                    events: [{{node: 'solve', status: 'completed', detail: 'feasible_timeout；已校验 1 个餐盘'}}],
                    plans: [{{ids: [row.id], items: [row], price_fen: row.price_fen, title: row.name,
                      reason: '时限内完成的测试候选。', nutrition: {{method: 'unknown', unit: 'g', protein: null, carbs: null, fiber: null, fat: null}}}}]
                  }}), {{status: 200, headers: {{'Content-Type': 'application/json'}}}});
                }}
                return window.__timeoutFetch(url, options);
              }};
              document.querySelector('#generate-button').click();
            }})()"""
        )
        client.wait_for("Boolean(document.querySelector('.plan-degraded'))", timeout=10)
        assert "未完成全部最优性证明" in client.evaluate("document.querySelector('.plan-degraded').innerText")
        client.evaluate("window.fetch = window.__timeoutFetch")
        client.evaluate("document.querySelector('.nav-item[data-view=\"menu\"]').click()")

        image_script = """(() => {
          const bytes = Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='), c => c.charCodeAt(0));
          const file = new File([bytes], 'menu.png', {type: 'image/png'});
          const transfer = new DataTransfer();
          transfer.items.add(file);
          const input = document.querySelector('#menu-image-input');
          input.files = transfer.files;
          input.dispatchEvent(new Event('change', {bubbles: true}));
        })()"""
        client.evaluate(image_script)
        client.evaluate("document.querySelector('#menu-preview-submit').click()")
        client.wait_for("Boolean(document.querySelector('.draft-error'))", timeout=15)
        assert "菜单识别未启用" in client.evaluate("document.querySelector('.draft-error').innerText")
        client.evaluate("document.querySelector('.draft-panel').scrollIntoView({block:'start'})")
        client.evaluate("document.querySelector('#toast-region').replaceChildren()")
        client.screenshot(EVIDENCE / "desktop-07-ocr-http-unavailable.png", full_page=False)

        client.evaluate("document.querySelector('#adapter-mode-toggle').click()")
        client.wait_for(
            "!document.querySelector('#mock-banner').hidden && document.querySelector('#overview-dish-count').textContent === '1'",
            timeout=15,
        )
        client.evaluate("document.querySelector('.nav-item[data-view=\"plan\"]').click()")
        client.wait_for("document.querySelector('.plan-card')?.innerText.includes('Mock 合同夹具')", timeout=15)
        unknown_values = client.evaluate(
            "[...document.querySelectorAll('.nutrition-value')].map(node => node.textContent)"
        )
        assert unknown_values and all(value == "未知" for value in unknown_values), unknown_values
        client.evaluate("document.querySelector('#results-section').scrollIntoView({block:'start'})")
        time.sleep(0.25)
        client.screenshot(EVIDENCE / "desktop-08-mock-unknown-nutrition.png", full_page=False)

        client.evaluate("document.querySelector('.nav-item[data-view=\"menu\"]').click()")
        client.wait_for("document.querySelectorAll('.menu-list-item').length === 1")
        client.evaluate(image_script)
        client.evaluate("document.querySelector('#menu-preview-submit').click()")
        client.wait_for("Boolean(document.querySelector('.draft-table'))", timeout=15)
        assert "示例套餐" in client.evaluate("document.querySelector('.draft-table').innerText")
        assert "未导入" in client.evaluate("document.querySelector('.draft-result').innerText")
        client.evaluate("document.querySelector('.draft-panel').scrollIntoView({block:'start'})")
        client.screenshot(EVIDENCE / "desktop-09-mock-draft-preview.png", full_page=False)

        client.evaluate("document.querySelector('.nav-item[data-view=\"decision\"]').click()")
        client.wait_for("Boolean(document.querySelector('.lab-event'))", timeout=10)
        assert "Mock 合同夹具" in client.evaluate("document.querySelector('#decision-mode').innerText")
        client.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.45)
        client.screenshot(EVIDENCE / "desktop-10-decision-lab.png", full_page=False)

        client.evaluate("document.querySelector('#mock-to-http').click()")
        client.wait_for(
            "document.querySelector('#mock-banner').hidden && document.querySelector('#overview-dish-count').textContent === '1197'",
            timeout=20,
        )
        client.wait_for("window.NutriCampus.state.busy === false", timeout=30)

        client.evaluate("document.querySelector('.nav-item[data-view=\"menu\"]').click()")
        client.wait_for("Boolean(document.querySelector('#menu-result-summary').innerText.includes('40 / 1197'))")
        assert client.evaluate("document.querySelectorAll('.menu-list-item').length === 40")
        client.evaluate("document.querySelector('[data-menu-action=\"load-more\"]').click()")
        client.wait_for("document.querySelectorAll('.menu-list-item').length === 80")
        unique_price = json.loads(client.evaluate(
            """JSON.stringify((() => {
              const counts = new Map();
              for (const dish of window.NutriCampus.state.menu) {
                counts.set(dish.price_fen, (counts.get(dish.price_fen) || 0) + 1);
              }
              const [fen] = [...counts.entries()].find(([, count]) => count === 1)
                || [...counts.entries()].sort((a, b) => a[1] - b[1])[0];
              return {fen, query: (fen / 100).toFixed(2)};
            })())"""
        ))
        client.evaluate(
            f"(() => {{ const input = document.querySelector('#menu-search'); input.value = {json.dumps(unique_price['query'])}; input.dispatchEvent(new Event('change', {{bubbles:true}})); input.dispatchEvent(new Event('input', {{bubbles:true}})); }})()"
        )
        client.wait_for("document.querySelectorAll('.menu-list-item').length === 1")
        assert str(unique_price["fen"] // 100) in client.evaluate(
            "document.querySelector('.menu-list-item .dish-price').innerText"
        )
        client.evaluate("document.querySelector('#menu-clear-filters').click()")
        client.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.35)
        client.screenshot(EVIDENCE / "desktop-12-large-menu.png", full_page=False)

        client.evaluate("document.querySelector('.nav-item[data-view=\"plan\"]').click()")
        client.evaluate("document.querySelector('#reset-conversation').click()")
        client.evaluate(
            "(() => { const input = document.querySelector('#chat-input'); input.value = '预算25元，口味不限，所有食堂，可以吃蛋'; input.dispatchEvent(new Event('input', {bubbles:true})); document.querySelector('#chat-form').dispatchEvent(new Event('submit', {bubbles:true, cancelable:true})); })()"
        )
        client.wait_for(
            "!document.querySelector('#generate-button').classList.contains('is-loading') && Boolean(document.querySelector('.plan-card'))",
            timeout=45,
        )
        canteen_state = json.loads(client.evaluate("""JSON.stringify({
          value: document.querySelector('#canteen-select').value,
          options: [...document.querySelector('#canteen-select').options].map(option => option.value),
          condition: window.NutriCampus.state.conditions.canteen,
          prefs: window.NutriCampus.state.conditions.prefs,
          understanding: document.querySelector('#assistant-thread').innerText
        })"""))
        assert canteen_state["value"] == "", canteen_state
        assert canteen_state["prefs"] == [], canteen_state
        assert client.evaluate("document.querySelector('#custom-budget').value === '25'")
        assert "本次请求的条件摘要" in client.evaluate("document.querySelector('#assistant-thread').innerText")
        client.screenshot(EVIDENCE / "desktop-14-natural-language-plan.png", full_page=False)
        client.evaluate(
            """(() => {
              window.__phase2ChatFetch = window.fetch.bind(window);
              window.fetch = async (url, options = {}) => {
                if (String(url).endsWith('/api/chat')) {
                  await new Promise(resolve => setTimeout(resolve, 350));
                  return new Response(JSON.stringify({error: {code: 'SERVICE_UNAVAILABLE', message: '模拟 Agent 暂时不可用'}}), {
                    status: 503,
                    headers: {'Content-Type': 'application/json'}
                  });
                }
                return window.__phase2ChatFetch(url, options);
              };
              const input = document.querySelector('#chat-input');
              input.value = '换一道配菜';
              input.dispatchEvent(new Event('input', {bubbles: true}));
              document.querySelector('#chat-form').requestSubmit();
            })()"""
        )
        client.wait_for("Boolean(document.querySelector('.message.is-loading'))", timeout=5)
        client.wait_for("Boolean(document.querySelector('[data-chat-retry]'))", timeout=15)
        assert "模拟 Agent 暂时不可用" in client.evaluate("document.querySelector('#assistant-thread').innerText")
        client.screenshot(EVIDENCE / "desktop-15-chat-error-retry.png", full_page=False)
        client.evaluate("window.fetch = window.__phase2ChatFetch")
        client.evaluate(
            "(() => { const canteen = document.querySelector('#canteen-select'); canteen.value = ''; canteen.dispatchEvent(new Event('change', {bubbles:true})); const budget = document.querySelector('#custom-budget'); budget.value = '30'; budget.dispatchEvent(new Event('input', {bubbles:true})); })()"
        )
        client.evaluate("document.querySelector('[data-chat-retry]').click()")
        client.wait_for(
            "document.querySelectorAll('.understanding-card').length >= 2 && !document.querySelector('#generate-button').classList.contains('is-loading')",
            timeout=45,
        )
        if client.evaluate("Boolean(document.querySelector('.swap-preview-card'))"):
            client.evaluate("document.querySelector('[data-swap-action=\"cancel\"]').click()")
        client.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1280, "height": 900, "deviceScaleFactor": 1, "mobile": False},
        )
        time.sleep(0.3)
        tablet_width = client.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        assert tablet_width <= 1280, f"1280px document overflows: {tablet_width}px"
        client.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True},
        )
        time.sleep(0.4)
        client.wait_for("Boolean(document.querySelector('.plan-card'))")
        width = client.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        assert width <= 390, f"mobile document overflows: {width}px"
        client.evaluate("document.querySelector('.mobile-nav-item[data-view=\"overview\"]').click()")
        client.wait_for("document.querySelector('#view-overview').hidden === false")
        client.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.45)
        client.evaluate("document.querySelector('#toast-region').replaceChildren()")
        time.sleep(0.1)
        mobile_overview_width = client.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        assert mobile_overview_width <= 390, f"mobile overview overflows: {mobile_overview_width}px"
        client.screenshot(EVIDENCE / "mobile-01-overview.png", full_page=False)
        client.evaluate("document.querySelector('.mobile-nav-item[data-view=\"plan\"]').click()")
        client.wait_for("document.querySelector('#view-plan').hidden === false")
        client.evaluate("document.querySelector('#toast-region').replaceChildren()")
        time.sleep(0.45)
        client.screenshot(EVIDENCE / "mobile-02-workbench.png", full_page=False)
        client.evaluate("document.querySelector('#results-section').scrollIntoView({block:'start'})")
        time.sleep(0.25)
        client.screenshot(EVIDENCE / "mobile-03-plan-result.png", full_page=False)

        client.call(
            "Network.emulateNetworkConditions",
            {
                "offline": True,
                "latency": 0,
                "downloadThroughput": 0,
                "uploadThroughput": 0,
                "connectionType": "none",
            },
        )
        client.evaluate("document.querySelector('#retry-connection').click()")
        client.wait_for(
            "!document.querySelector('#offline-banner').hidden && getComputedStyle(document.querySelector('#offline-banner')).display !== 'none'",
            timeout=15,
        )
        client.evaluate("window.scrollTo(0, 0)")
        client.evaluate("document.querySelector('#toast-region').replaceChildren()")
        client.screenshot(EVIDENCE / "mobile-04-offline.png", full_page=False)
        accessibility = json.loads(client.evaluate(
            """JSON.stringify({
              unnamedButtons: [...document.querySelectorAll('button')].filter(button =>
                !(button.innerText.trim() || button.getAttribute('aria-label') || button.title)
              ).length,
              unlabeledFields: [...document.querySelectorAll('input:not([type="hidden"]), select, textarea')].filter(field =>
                !(field.getAttribute('aria-label') || field.getAttribute('aria-labelledby') || field.closest('label') ||
                  (field.id && document.querySelector(`label[for="${CSS.escape(field.id)}"]`)))
              ).length
            })"""
        ))
        assert accessibility == {"unnamedButtons": 0, "unlabeledFields": 0}, accessibility
        client.call(
            "Emulation.setEmulatedMedia",
            {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]},
        )
        reduced_motion = client.evaluate(
            "getComputedStyle(document.querySelector('.view.is-active')).animationDuration"
        )
        assert reduced_motion in {"0s", "0.01ms", "1e-05s"}, reduced_motion
        exceptions = [event for event in client.events if event.get("method") == "Runtime.exceptionThrown"]
        console_errors = [
            event for event in client.events
            if event.get("method") == "Runtime.consoleAPICalled"
            and event.get("params", {}).get("type") == "error"
        ]
        assert not exceptions, f"uncaught browser exceptions: {exceptions}"
        assert not console_errors, f"browser console errors: {console_errors}"
        client.call("Network.emulateNetworkConditions", {
            "offline": False, "latency": 0, "downloadThroughput": -1,
            "uploadThroughput": -1, "connectionType": "ethernet",
        })
        check_joint_campus(client, campus_db)
        print("TASK-011 CDP browser smoke passed")
        print(f"Evidence: {EVIDENCE}")
    finally:
        if client:
            client.close()
        if edge_process and edge_process.poll() is None:
            edge_process.terminate()
            try:
                edge_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                edge_process.kill()
        if api.poll() is None:
            api.terminate()
            try:
                api.wait(timeout=5)
            except subprocess.TimeoutExpired:
                api.kill()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    run()
