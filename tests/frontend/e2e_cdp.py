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
SHOT_PREFIX = "phase2-"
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


def run() -> None:
    edge = next((path for path in EDGE_CANDIDATES if path.is_file()), None)
    if edge is None:
        raise SystemExit("Microsoft Edge was not found; set up a Chromium browser to run this evidence test.")

    EVIDENCE.mkdir(exist_ok=True)
    api_port = free_port()
    debug_port = free_port()
    profile = Path(tempfile.mkdtemp(prefix="nutricampus-edge-"))
    api = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "services.api.server",
            "--port",
            str(api_port),
            "--web-dir",
            str(WEB),
        ],
        cwd=ROOT,
        env={**os.environ, "NUTRICAMPUS_OPTIMIZER_MODULE": "services.api.optimization"},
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
        client.wait_for("document.querySelector('#overview-dish-count').textContent === '27'", timeout=20)
        assert "27" in client.evaluate("document.querySelector('.overview-metrics').innerText")
        overview_width = client.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)")
        assert overview_width <= 1440, f"desktop overview overflows: {overview_width}px"
        time.sleep(0.45)
        client.screenshot(EVIDENCE / "desktop-01-overview.png")
        client.evaluate("document.querySelector('.nav-item[data-view=\"plan\"]').click()")
        client.wait_for("Boolean(document.querySelector('.plan-card'))", timeout=20)
        assert "规则模式" in client.evaluate("document.querySelector('#service-pill').innerText")
        assert client.evaluate("document.querySelectorAll('.dish-row').length >= 1")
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
        assert client.evaluate("document.querySelector('#custom-budget').value === '30'")
        if client.evaluate("Boolean(document.querySelector('.swap-preview-card'))"):
            preview_ids = client.evaluate("window.NutriCampus.state.preview.afterPlan.ids")
            assert any(item_id in preview_ids for item_id in parsed["preserveIds"])
            client.evaluate("document.querySelector('[data-swap-action=\"cancel\"]').click()")
        client.evaluate("document.querySelector('#assistant-thread').scrollIntoView({block:'center'})")
        time.sleep(0.25)
        client.screenshot(EVIDENCE / "desktop-03-ai-understanding.png", full_page=False)

        client.evaluate(
            "(() => { const input = document.querySelector('#custom-budget'); input.value = '0.01'; input.dispatchEvent(new Event('input', {bubbles:true})); document.querySelector('#generate-button').click(); })()"
        )
        client.wait_for("Boolean(document.querySelector('.infeasible-state'))", timeout=20)
        assert "没有可行餐盘" in client.evaluate("document.querySelector('.infeasible-state').innerText")
        client.evaluate("document.querySelector('#toast-region').replaceChildren()")
        client.screenshot(EVIDENCE / "desktop-03-infeasible.png")

        client.evaluate("document.querySelector('[data-goal=\"strength\"]').click()")
        client.evaluate("document.querySelector('[data-budget=\"2500\"]').click()")
        client.evaluate("document.querySelector('#generate-button').click()")
        client.wait_for(
            "!document.querySelector('#generate-button').classList.contains('is-loading') && Boolean(document.querySelector('.plan-card'))",
            timeout=20,
        )
        client.evaluate(
            "(() => { const input = document.querySelector('#chat-input'); input.value = '换掉配菜，想试试鱼'; input.dispatchEvent(new Event('input', {bubbles:true})); document.querySelector('#chat-form').requestSubmit(); })()"
        )
        client.wait_for("Boolean(document.querySelector('.swap-preview-card'))", timeout=20)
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
            timeout=20,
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
        client.screenshot(EVIDENCE / "desktop-06-menu.png", full_page=False)

        client.evaluate(
            "(() => { const input = document.querySelector('#menu-search'); input.value = '番茄'; input.dispatchEvent(new Event('input', {bubbles:true})); })()"
        )
        client.wait_for("document.querySelectorAll('.menu-list-item').length === 1")
        assert "番茄炒蛋" in client.evaluate("document.querySelector('.menu-list-item').innerText")
        client.evaluate(
            "(() => { const input = document.querySelector('#menu-search'); input.value = ''; input.dispatchEvent(new Event('input', {bubbles:true})); const select = document.querySelector('#menu-canteen'); select.value = '一食堂'; select.dispatchEvent(new Event('change', {bubbles:true})); const category = document.querySelector('#menu-category'); category.value = '配菜'; category.dispatchEvent(new Event('change', {bubbles:true})); })()"
        )
        filtered = client.evaluate(
            "[...document.querySelectorAll('.menu-list-item')].map(node => node.innerText)"
        )
        assert filtered and all("一食堂" in text and "配菜" in text for text in filtered)
        client.screenshot(EVIDENCE / "desktop-11-menu-filtered.png", full_page=False)
        client.evaluate(
            "(() => { const canteen = document.querySelector('#menu-canteen'); canteen.value = ''; canteen.dispatchEvent(new Event('change', {bubbles:true})); const category = document.querySelector('#menu-category'); category.value = ''; category.dispatchEvent(new Event('change', {bubbles:true})); })()"
        )
        client.wait_for("document.querySelectorAll('.menu-list-item').length === 27")

        client.evaluate(
            """(() => {
              window.__task011OriginalFetch = window.fetch.bind(window);
              window.fetch = async (url, options = {}) => {
                if (String(url).endsWith('/api/chat')) {
                  const before = window.NutriCampus.state.currentPlan;
                  const replacement = window.NutriCampus.state.menu.find(d =>
                    d.available && d.category === '配菜' && !before.ids.includes(d.id)
                  );
                  const items = before.items.map(d => d.category === '配菜' ? replacement : d);
                  const plan = {
                    ...before,
                    ids: items.map(d => d.id),
                    items,
                    price_fen: items.reduce((sum, d) => sum + d.price_fen, 0),
                    title: items.map(d => d.name).join(' · '),
                    reason: '显式测试替身：模拟模型返回的候选餐盘。'
                  };
                  return new Response(JSON.stringify({
                    status: 'ok', mode: 'live_model', plans: [plan], warnings: [],
                    citations: [{title: '膳食指南测试引用', source: 'test-double-only'}],
                    events: [
                      {node: 'test_double_agent', status: 'completed', detail: '测试替身：模拟真实模型方案返回'},
                      {node: 'validate', status: 'completed', detail: '测试替身：模拟服务端复核'}
                    ]
                  }), {status: 200, headers: {'Content-Type': 'application/json'}});
                }
                return window.__task011OriginalFetch(url, options);
              };
              const input = document.querySelector('#chat-input');
              input.value = '按模型建议换一道配菜';
              input.dispatchEvent(new Event('input', {bubbles: true}));
              document.querySelector('#chat-form').requestSubmit();
            })()"""
        )
        client.wait_for("Boolean(document.querySelector('.swap-preview-card'))", timeout=15)
        assert "对话服务" in client.evaluate("document.querySelector('#swap-preview').innerText")
        assert "test_double_agent" in client.evaluate("document.querySelector('#events-list').innerText")
        client.evaluate("document.querySelector('[data-swap-action=\"cancel\"]').click()")
        client.evaluate("window.fetch = window.__task011OriginalFetch")
        client.evaluate("document.querySelector('.nav-item[data-view=\"decision\"]').click()")
        client.wait_for("document.querySelectorAll('.pipeline-stage[data-state=\"completed\"]').length >= 2")
        assert "test_double_agent" in client.evaluate("document.querySelector('#decision-events').innerText")
        assert "膳食指南测试引用" in client.evaluate("document.querySelector('#decision-facts').innerText")
        time.sleep(0.35)
        client.screenshot(EVIDENCE / "desktop-13-agent-decision-lab.png", full_page=False)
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
            "document.querySelector('#mock-banner').hidden && document.querySelector('#overview-dish-count').textContent === '27'",
            timeout=20,
        )

        large_menu_script = """(() => {
          const categories = ['主食', '配菜', '蔬菜', '套餐'];
          const dishes = Array.from({length: 1200}, (_, i) => {
            const floor = `${i % 3 + 1}楼`;
            return {
              id: `large-${i}`,
              name: `测试菜品 ${String(i).padStart(4, '0')}`,
              canteen: i % 2 === 0 ? '养贤府' : '家和堂',
              floor,
              window: `${floor}${i % 8 + 1}号档口`,
              category: categories[i % categories.length],
              price_fen: 1000 + (i % 100) * 10,
              available: true,
              spicy: i % 7 === 0,
              meat: i % 3 === 0,
              egg: false,
              mushroom: i % 5 === 0,
              origin: 'demo',
              source: 'phase2-large-menu-test-double'
            };
          });
          const nativeFetch = window.fetch.bind(window);
          window.fetch = async (url, options = {}) => {
            const target = String(url);
            if (target.includes('/api/menu')) {
              return new Response(JSON.stringify({dishes}), {
                status: 200,
                headers: {'Content-Type': 'application/json'}
              });
            }
            if (target.includes('/api/plan')) {
              const items = ['主食', '配菜', '蔬菜'].map(category =>
                dishes.find(dish => dish.category === category)
              );
              return new Response(JSON.stringify({
                status: 'ok', mode: 'rule', warnings: ['大规模菜单测试替身'],
                events: [{node: 'large_menu_test_double', status: 'completed', detail: '1200 条菜单分批渲染测试'}],
                plans: [{
                  ids: items.map(dish => dish.id), items,
                  price_fen: items.reduce((sum, dish) => sum + dish.price_fen, 0),
                  title: items.map(dish => dish.name).join(' · '),
                  reason: '仅用于浏览器性能测试，不写入产品菜单。',
                  nutrition: {method: 'unknown', unit: 'g', protein: null, carbs: null, fiber: null, fat: null}
                }]
              }), {status: 200, headers: {'Content-Type': 'application/json'}});
            }
            return nativeFetch(url, options);
          };
        })()"""
        injected = client.call(
            "Page.addScriptToEvaluateOnNewDocument",
            {"source": large_menu_script},
        )["identifier"]
        client.call("Page.reload", {"ignoreCache": True})
        client.wait_for("document.querySelector('#overview-dish-count').textContent === '1200'", timeout=20)
        client.evaluate("document.querySelector('.nav-item[data-view=\"menu\"]').click()")
        client.wait_for("Boolean(document.querySelector('#menu-result-summary').innerText.includes('40 / 1200'))")
        assert client.evaluate("document.querySelectorAll('.menu-list-item').length === 40")
        client.evaluate("document.querySelector('[data-menu-action=\"load-more\"]').click()")
        client.wait_for("document.querySelectorAll('.menu-list-item').length === 80")
        client.evaluate(
            "(() => { const input = document.querySelector('#menu-search'); input.value = '测试菜品 1199'; input.dispatchEvent(new Event('input', {bubbles:true})); })()"
        )
        client.wait_for("document.querySelectorAll('.menu-list-item').length === 1")
        client.evaluate("document.querySelector('#menu-clear-filters').click()")
        client.evaluate(
            "(() => { const input = document.querySelector('#menu-search'); input.value = '19.9'; input.dispatchEvent(new Event('input', {bubbles:true})); })()"
        )
        client.wait_for("document.querySelector('#menu-result-summary').innerText.includes('/ 12')")
        price_results = client.evaluate(
            "[...document.querySelectorAll('.menu-list-item .dish-price')].map(node => node.innerText)"
        )
        assert price_results and all("¥19.90" in value for value in price_results), price_results
        client.evaluate("document.querySelector('#menu-clear-filters').click()")
        client.evaluate(
            "(() => { const canteen = document.querySelector('#menu-canteen'); canteen.value = '养贤府'; canteen.dispatchEvent(new Event('change', {bubbles:true})); const floor = document.querySelector('#menu-floor'); floor.value = '3楼'; floor.dispatchEvent(new Event('change', {bubbles:true})); const category = document.querySelector('#menu-category'); category.value = '蔬菜'; category.dispatchEvent(new Event('change', {bubbles:true})); })()"
        )
        large_filtered = client.evaluate(
            "[...document.querySelectorAll('.menu-list-item')].map(node => node.innerText)"
        )
        assert large_filtered and all("养贤府" in text and "3楼" in text and "蔬菜" in text for text in large_filtered), large_filtered[:2]
        client.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.35)
        client.screenshot(EVIDENCE / "desktop-12-large-menu.png", full_page=False)
        client.call("Page.removeScriptToEvaluateOnNewDocument", {"identifier": injected})
        client.call("Page.reload", {"ignoreCache": True})
        client.wait_for("document.querySelector('#overview-dish-count').textContent === '27'", timeout=20)

        client.evaluate("document.querySelector('.nav-item[data-view=\"plan\"]').click()")
        client.evaluate(
            "(() => { window.NutriCampus.state.currentPlan = null; window.NutriCampus.state.result = null; const input = document.querySelector('#chat-input'); input.value = '预算25元，不吃辣，只去一食堂'; input.dispatchEvent(new Event('input', {bubbles:true})); document.querySelector('#chat-form').requestSubmit(); })()"
        )
        client.wait_for(
            "!document.querySelector('#generate-button').classList.contains('is-loading') && Boolean(document.querySelector('.plan-card'))",
            timeout=25,
        )
        assert client.evaluate("document.querySelector('#canteen-select').value === '一食堂'")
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
              input.value = '换一道鱼';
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
        client.wait_for("Boolean(document.querySelector('.swap-preview-card'))", timeout=25)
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
