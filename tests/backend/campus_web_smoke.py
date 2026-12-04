"""Capture the actual campus-mode UI while exercising its same-origin API."""
import argparse
import json
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright


def capture(page, base, output):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    with page.expect_response(base + "/api/menu") as pending:
        page.goto(base + "/", wait_until="domcontentloaded")
    response = pending.value
    assert response.ok
    menu = response.json()
    assert menu["menu_mode"] == "campus" and menu["school"] == "浙江工业大学"
    dishes = menu["dishes"]
    assert len(dishes) == 1197
    assert sum("nutrition" in item for item in dishes) == 1196
    assert all(item.get("price_unit") and item.get("source_ids") for item in dishes)
    assert all(item["name"] != "加面" for item in dishes)
    assert all(item["origin"] == "collected" and item["review_state"] == "needs_review"
               and item["available"] is None and item["reference_eligible"] for item in dishes)

    def select_view(name):
        page.locator(f'.nav-item[data-view="{name}"]').click()
        expect(page.locator(f"#view-{name}")).to_be_visible()

    def screenshot(name):
        page.screenshot(path=output / name, animations="disabled")

    expect(page.locator("#overview-dish-count")).to_have_text("1197")
    expect(page.locator("#overview-canteen-count")).to_have_text("2")
    screenshot("01-campus-overview.png")

    select_view("menu")
    for canteen, expected, filename in (
        ("养贤府", 23, "02-yangxianfu-menu.png"),
        ("家和堂", 12, "03-jiahetang-menu.png"),
    ):
        page.locator("#menu-canteen").select_option(canteen)
        page.locator("#menu-category").select_option("蔬菜")
        items = page.locator("#menu-list .menu-list-item")
        expect(items).to_have_count(expected)
        expect(items.first).to_contain_text(canteen)
        expect(items.first).to_contain_text("供应未知")
        expect(items.first.locator(".dish-price")).to_contain_text("¥")
        items.first.locator("summary").click()
        expect(items.first.locator(".source-disclosure")).to_contain_text("SRC-CANTEEN")
        page.locator(".menu-toolbar").evaluate("element => element.scrollIntoView({block:'start'})")
        screenshot(filename)

    select_view("plan")
    expect(page.locator("#generate-button")).to_be_enabled(timeout=15000)
    page.locator("#canteen-select").select_option("养贤府")
    page.locator('.segment[data-budget="1500"]').click()
    def selected_canteen(response):
        return (response.url == base + "/api/plan"
                and response.request.method == "POST"
                and response.request.post_data_json.get("canteen") == "养贤府")

    with page.expect_response(selected_canteen, timeout=15000) as pending:
        page.locator("#generate-button").click()
    response = pending.value
    assert response.ok
    result = response.json()
    assert result["status"] == "ok" and result["mode"] == "rule", result
    assert result["menu_mode"] == "campus"
    for plan in result["plans"]:
        assert plan["price_fen"] <= 1500
        assert {item["canteen"] for item in plan["items"]} == {"养贤府"}
        assert plan["nutrition"]["method"] == "reference_template_estimate"
        assert all(len(plan["nutrition"][key]) == 2 for key in ("protein", "carbs", "fiber", "fat"))
    assert any("cp_sat" in event["detail"] for event in result["events"]), result["events"]
    expect(page.locator("#generate-button")).to_be_enabled(timeout=15000)
    expect(page.locator(".plan-card").first).to_be_visible()
    expect(page.locator("#nutrition-heading").locator("..")).to_contain_text("按参考份量")
    expect(page.locator(".nutrition-value").first).to_contain_text(" g")
    expect(page.locator(".plan-warnings")).to_contain_text("价格和供应情况以食堂实际为准")
    page.locator(".plan-warnings").scroll_into_view_if_needed()
    screenshot("04-budget-15-yangxianfu.png")

    select_view("decision")
    expect(page.locator("#decision-events")).to_contain_text("cp_sat")
    expect(page.locator("#decision-events")).to_contain_text("独立校验")
    screenshot("05-decision-lab.png")
    def post(path, payload):
        response = page.request.post(base + path, data=payload)
        assert response.ok, (path, response.status)
        return response.json()

    whole = post("/api/plan", {"budget_fen": 3000})
    assert whole["status"] == "ok" and whole.get("backend") == "cp_sat", whole
    no_egg = post("/api/plan", {"budget_fen": 1500, "prefs": ["noEgg"]})
    assert no_egg["status"] == "infeasible" and not no_egg["plans"]
    page.locator("#knowledge-question").fill("健康饮食的四项核心原则是什么？")
    with page.expect_response(base + "/api/knowledge") as pending:
        page.locator("#knowledge-submit").click()
    knowledge = pending.value.json()
    assert knowledge["mode"] == "rule" and knowledge["retrieval_mode"] == "bm25_extract"
    assert knowledge["citations"] == ["KB-DIET-004"]
    expect(page.locator("#knowledge-result")).to_contain_text("离线资料摘录")
    expect(page.locator("#knowledge-sources a")).to_have_attribute("href", knowledge["sources"][0]["url"])
    page.locator("#knowledge-form").scroll_into_view_if_needed()
    screenshot("06-offline-bm25-knowledge.png")
    abstention = post("/api/knowledge", {"question": "菜单没写配料时，能否保证菜品完全不含鸡蛋？"})
    assert abstention["abstained"] and not abstention["citations"] and not abstention["sources"]
    draft = page.request.post(base + "/api/menu-preview", data={})
    assert draft.status == 503 and draft.json()["error"]["code"] == "VISION_UNAVAILABLE"
    chat = post("/api/chat", {"text": "我想换掉蔬菜", "budget_fen": 1500})
    assert chat["mode"] == "rule" and chat["status"] == "needs_clarification"
    assert not errors, errors
    (output / "browser-check.json").write_text(json.dumps({
        "menu_count": len(dishes), "school": menu["school"], "canteens": ["养贤府", "家和堂"],
        "browser_status": "passed", "model_mode": "rule", "plans": result["plans"], "events": result["events"],
        "whole_campus": whole, "unknown_egg": no_egg, "knowledge": knowledge, "offline_chat": chat,
        "knowledge_abstention": abstention, "preview_status": draft.status,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Campus browser passed: 1197 dishes, both canteens, full-campus and Yangxianfu CP-SAT, BM25 citation and abstention, offline draft and six screenshots.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("google-chrome"))
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 1000}, locale="zh-CN")
            capture(page, args.base.rstrip("/"), args.out)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
