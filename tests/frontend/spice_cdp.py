
"""Edge acceptance of campus mild planning and model-double swap over real HTTP."""
import argparse
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from agents import workflow
from services.api import campus_menu, core, model_context, spice
from services.api.integrations import Integrations
from services.api.optimization import solve, validate_plan, warmup
from services.api.server import APIHandler
from tests.frontend.e2e_cdp import CDP, EDGE_CANDIDATES, ROOT, WEB, free_port, wait_for_json


def run(output):
    output.mkdir(parents=True, exist_ok=True)
    edge = next(path for path in EDGE_CANDIDATES if path.is_file())
    debug_port = free_port()
    stages = []

    class ModelDouble:
        ready = True
        runtime_mode = "live_model"

        def complete(self, prompt, context):
            if prompt == workflow.SUPERVISOR_PROMPT:
                stages.append("Supervisor")
                return {"needs_clarification": True, "question": "请确认目标菜品。"}
            assert prompt == workflow.REVIEW_PROMPT
            stages.append("Review")
            return {"reasons": ["这份搭配包含不同类别的食物。"] * len(context["plans"])}

    class Handler(APIHandler):
        menu_mode = "campus"
        web_dir = WEB
        integrations = Integrations(solve, validate_plan, model_context.run_with_context, live=True)

        def log_message(self, *args):
            pass

    with TemporaryDirectory(ignore_cleanup_errors=True) as temp, patch.dict(os.environ, {
        "NUTRICAMPUS_CAMPUS_DB": str(Path(temp) / "campus.sqlite3"),
    }), patch.object(workflow, "ModelClient", ModelDouble), patch(
        "services.api.server.config.text_model_configured", return_value=True
    ), ThreadingHTTPServer(("127.0.0.1", 0), Handler) as api:
        source = ROOT / "services/api/campus_data"
        stats = campus_menu.import_catalog(source / "zjut-20261202.csv", source / "zjut-20261202-sources.csv")
        rows = campus_menu.enriched_menu()
        assert len(rows) == 1197 and stats["retained_candidates"] == 282
        warmup()
        thread = Thread(target=api.serve_forever, daemon=True)
        thread.start()
        proc = subprocess.Popen([
            str(edge), "--headless", "--disable-gpu", "--no-sandbox", "--disable-gpu-sandbox",
            "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-extensions", "--disable-component-update",
            "--disable-background-networking", "--disable-sync", "--no-first-run", "--no-default-browser-check",
            "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost",
            f"--remote-debugging-port={debug_port}", f"--remote-allow-origins=http://127.0.0.1:{debug_port}",
            f"--user-data-dir={Path(temp) / 'profile'}", f"http://127.0.0.1:{api.server_port}/",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        client = None
        try:
            pages = wait_for_json(f"http://127.0.0.1:{debug_port}/json")
            page = next(item for item in pages if item["type"] == "page" and item["url"].startswith("http://127.0.0.1"))
            client = CDP(page["webSocketDebuggerUrl"])
            client.call("Page.enable")
            client.call("Emulation.setDeviceMetricsOverride",
                        {"width": 1440, "height": 1020, "deviceScaleFactor": 1, "mobile": False})
            client.wait_for("window.NutriCampus?.state.menu?.length === 1197 && !window.NutriCampus.state.busy")
            client.evaluate("""(() => {
              document.querySelector('.nav-item[data-view="plan"]').click();
              const canteen = document.querySelector('#canteen-select');
              canteen.value = '家和堂';
              canteen.dispatchEvent(new Event('change', {bubbles:true}));
              document.querySelector('[data-budget="2000"]').click();
              document.querySelector('[data-taste="mild"]').click();
              window.__spiceRequests = {};
              const send = window.fetch.bind(window);
              window.fetch = async (url, options) => {
                const response = await send(url, options);
                const path = new URL(url, location.href).pathname;
                if (['/api/chat', '/api/plan'].includes(path)) {
                  window.__spiceRequests[path] = [response.status, JSON.parse(options.body),
                                                   await response.clone().json()];
                }
                return response;
              };
            })()""")
            client.wait_for("!window.NutriCampus.state.busy")
            client.evaluate("document.querySelector('#generate-button').click()")
            client.wait_for("!window.NutriCampus.state.busy && Boolean(window.__spiceRequests['/api/plan'])")
            plan_http, plan_request, planning = client.evaluate("window.__spiceRequests['/api/plan']")
            assert plan_http == 200 and planning["backend"] == "cp_sat" and planning["status"] == "ok", planning
            ix = next(i for i, p in enumerate(planning["plans"]) if any(x["category"] == "配菜" for x in p["items"]))
            client.evaluate(f"""document.querySelector('[data-plan-index="{ix}"]').click()""")
            plate = planning["plans"][ix]
            old_side = next(x for x in plate["items"] if x["category"] == "配菜")
            client.wait_for("document.querySelector('.plan-warnings').innerText.includes('辣度为参考')")

            def screenshot(name, selector):
                client.evaluate(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{block:'center'}})")
                png = client.call("Page.captureScreenshot", {"format": "png"})
                from base64 import b64decode
                (output / name).write_bytes(b64decode(png["data"]))

            screenshot("01-before-swap.png", ".plan-warnings")
            client.evaluate("""(() => {
              const input = document.querySelector('#chat-input');
              input.value = '保留主食，保留蔬菜，换一道配菜';
              input.dispatchEvent(new Event('input', {bubbles:true}));
              document.querySelector('#chat-form').requestSubmit();
            })()""")
            client.wait_for("!window.NutriCampus.state.busy && Boolean(window.__spiceRequests['/api/chat'])")
            chat_http, chat_request, chat = client.evaluate("window.__spiceRequests['/api/chat']")
            assert chat_http == 200 and chat["backend"] == "cp_sat" and chat["status"] == "ok", chat
            assert chat["confirmed_conditions"]["taste"] == "mild"
            assert old_side["id"] in chat["confirmed_conditions"]["excluded_ids"]
            for request in (plan_request, chat_request):
                assert (request["canteen"], request["budget_fen"], request["taste"]) == ("家和堂", 2000, "mild")
            for answer in (planning, chat):
                for plan in answer["plans"]:
                    assert plan["price_fen"] <= 2000 and all(spice.allows_mild(item) for item in plan["items"])
                    for check in (core.validate_plan, validate_plan):
                        assert check(plan["ids"], answer["confirmed_conditions"], rows)["pass"]
            client.wait_for("document.querySelector('.swap-preview-card')?.innerText.includes('辣度为参考')")
            screenshot("02-swap-preview.png", ".swap-preview-card")
            client.evaluate("""document.querySelector('[data-swap-action="apply"]').click()""")
            client.wait_for("window.NutriCampus.state.preview === null")
            final = client.evaluate("window.NutriCampus.state.currentPlan")
            assert old_side["id"] not in final["ids"]
            assert any(d["category"] == "配菜" for d in final["items"])
            assert set(plate["ids"]) - {old_side["id"]} <= set(final["ids"])
            assert final["ids"] == chat["plans"][0]["ids"]
            assert client.evaluate("window.NutriCampus.state.conditions.taste") == "mild"
            screenshot("03-after-swap.png", ".plan-warnings")
            client.evaluate("""(() => {
              document.querySelector('.nav-item[data-view="menu"]').click();
              document.querySelector('#menu-canteen').value = '家和堂';
              document.querySelector('#menu-canteen').dispatchEvent(new Event('change', {bubbles:true}));
              const search = document.querySelector('#menu-search');
              search.value = '煎蛋';
              search.dispatchEvent(new Event('input', {bubbles:true}));
            })()""")
            client.wait_for("document.querySelector('#menu-list .menu-list-item .source-disclosure')")
            client.evaluate("document.querySelector('#menu-list .menu-list-item .source-disclosure').open=true")
            info = client.evaluate("document.querySelector('#menu-list .menu-list-item .source-disclosure').innerText")
            assert "参考不辣" in info and "按档口常见做法参考不辣" in info, info
            screenshot("04-label-source.png", "#menu-list .menu-list-item .source-disclosure")
            assert stages == ["Supervisor", "Review"], stages
            result = {"model": "ModelDouble", "paid_requests": 0, "menu_count": len(rows), "solver": "cp_sat",
                      "browser": client.call("Browser.getVersion")["userAgent"], "plan_http": plan_http,
                      "chat_http": chat_http, "plan_request": plan_request, "chat_request": chat_request,
                      "initial": plate, "swapped": final, "removed": old_side, "model_stages": stages}
            (output / "acceptance.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8")
            print(json.dumps({"initial_fen": plate["price_fen"], "swapped_fen": final["price_fen"],
                              "before": plate["ids"], "after": final["ids"], "stages": stages}, ensure_ascii=False))
        finally:
            if client is not None:
                client.close()
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=8)
            api.shutdown()
            thread.join(timeout=8)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=ROOT / "test-results/spice-edge", type=Path)
    run(parser.parse_args().out)
