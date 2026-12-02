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

        client.evaluate("document.querySelector('.nav-item[data-view=\"plan\"]').click()")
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
