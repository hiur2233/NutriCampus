"""SQLite menu, exact single-meal search, and independent result verification."""
from __future__ import annotations

import argparse
import csv
import heapq
import itertools
import json
import os
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date, datetime
from pathlib import Path

from .spice import allows_mild

ROOT = Path(__file__).resolve().parents[2]
CATEGORIES = ("主食", "配菜", "蔬菜")
PREF_TAGS = {"noEgg": "egg", "noMeat": "meat", "noMushroom": "mushroom"}
TAGS = ("spicy", "meat", "egg", "mushroom")
NUTRIENTS = ("protein", "carbs", "fiber", "fat")
# V3 illustrative serving ranges in grams. Only eligible for demo dishes.
RANGES = {
    "rice": [(3, 6), (40, 65), (0, 2), (0, 2)],
    "grain": [(4, 7), (35, 60), (2, 5), (1, 4)],
    "sweet": [(1, 4), (25, 50), (2, 6), (0, 2)],
    "egg": [(8, 16), (4, 15), (1, 4), (7, 18)],
    "chicken": [(14, 28), (6, 20), (1, 4), (7, 20)],
    "fish": [(14, 28), (0, 10), (0, 2), (4, 15)],
    "beef": [(12, 25), (8, 25), (1, 4), (8, 22)],
    "tofu": [(8, 18), (4, 16), (1, 5), (6, 18)],
    "veg": [(2, 5), (4, 14), (2, 6), (3, 12)],
    "corn": [(3, 6), (25, 45), (2, 5), (1, 4)],
    "mixed": [(15, 30), (40, 80), (3, 8), (10, 28)],
}
COLUMNS = ("id", "name", "canteen", "window", "category", "price_fen",
           *TAGS, "available", "source", "origin")
INSERT = f"INSERT INTO dishes ({', '.join(COLUMNS)}) VALUES ({', '.join(':'+k for k in COLUMNS)})"
SCHEMA = """CREATE TABLE IF NOT EXISTS dishes (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, canteen TEXT NOT NULL, window TEXT NOT NULL,
    category TEXT NOT NULL, price_fen INTEGER NOT NULL CHECK(price_fen > 0),
    spicy INTEGER, meat INTEGER, egg INTEGER, mushroom INTEGER,
    available INTEGER NOT NULL CHECK(available IN (0,1)), source TEXT NOT NULL,
    origin TEXT NOT NULL CHECK(origin IN ('demo','collected'))
)"""


def _demo_rows():
    html = (ROOT / "prototype" / "校园营养搭子-V3.html").read_text(encoding="utf-8")
    start = html.index("const DEMO_DISHES=") + len("const DEMO_DISHES=")
    rows, _ = json.JSONDecoder().raw_decode(html[start:])
    for row in rows:
        yield dict(row, price_fen=round(row["price"] * 100), available=True, origin="demo")


def _connect():
    path = Path(os.environ.get("NUTRICAMPUS_DB", ROOT / "data" / "nutricampus.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(SCHEMA)
            if not db.execute("SELECT 1 FROM dishes LIMIT 1").fetchone():
                db.executemany(INSERT, _demo_rows())
    except Exception:
        db.close()
        raise
    return db


def menu():
    """One consistent, ordered snapshot used by search and post-search validation."""
    with closing(_connect()) as db:
        rows = [dict(row) for row in db.execute("SELECT * FROM dishes ORDER BY id")]
    for row in rows:
        for key in (*TAGS, "available"):
            row[key] = None if row[key] is None else bool(row[key])
    return rows


def _ids(payload, field):
    value = payload.get(field, [])
    if not isinstance(value, list) or len(value) > 500 or any(
        not isinstance(x, str) or not x.strip() or len(x) > 100 for x in value
    ):
        raise ValueError(f"{field} 应为菜品编号或偏好名称列表")
    return set(value)


def _conditions(payload):
    if not isinstance(payload, dict):
        raise ValueError("配餐条件应为对象")
    budget = payload.get("budget_fen", 2000)
    if type(budget) is not int or not 1 <= budget <= 100000:
        raise ValueError("budget_fen 应为 1 至 100000 的整数分")
    canteen = payload.get("canteen", "")
    taste = payload.get("taste", "all")
    goal = payload.get("goal", "balanced")
    prefs = _ids(payload, "prefs")
    if not isinstance(canteen, str) or len(canteen) > 100:
        raise ValueError("食堂名称无效")
    if taste not in ("all", "mild", "spicy") or goal not in ("balanced", "strength", "activity"):
        raise ValueError("运动安排或口味无效")
    if prefs - PREF_TAGS.keys():
        raise ValueError("无法识别的饮食偏好")
    return dict(budget=budget, canteen=canteen, taste=taste, goal=goal,
                tags=[PREF_TAGS[p] for p in sorted(prefs)],
                excluded=_ids(payload, "excluded_ids"), previous=_ids(payload, "previous_ids"))


def validate_plan(ids, payload, dishes=None, *, required_ids=()):
    """Recalculate price, composition, availability and restrictions from menu facts."""
    c = _conditions(payload)
    inventory = {d["id"]: d for d in (menu() if dishes is None else dishes)}
    if not isinstance(ids, (list, tuple)) or not ids or any(
        not isinstance(i, str) or i not in inventory for i in ids
    ):
        return {"pass": False, "violations": ["未知菜品或空餐盘"], "price_fen": 0}
    items = [inventory[i] for i in ids]
    errors = []
    if not set(required_ids).issubset(ids):
        errors.append("缺少用户明确保留的菜品")
    if len(set(ids)) != len(ids):
        errors.append("重复菜品")
    cats = sorted(d["category"] for d in items)
    if cats != sorted(CATEGORIES) and cats != ["套餐"]:
        errors.append("餐盘类别不完整")
    cans = {d["canteen"] for d in items}
    if len(cans) != 1 or c["canteen"] not in ("", "all", "所有食堂") and c["canteen"] not in cans:
        errors.append("食堂范围不符")
    price = sum(d["price_fen"] for d in items)
    if price > c["budget"]:
        errors.append("超预算")
    if any(d["available"] is not True for d in items):
        errors.append("菜品供应未确认")
    if c["excluded"].intersection(ids):
        errors.append("包含已排除菜品")
    if any(d[tag] is not False for d in items for tag in c["tags"]):
        errors.append("配料存在或信息未知")
    if c["taste"] == "mild" and any(not allows_mild(d) for d in items):
        errors.append("不满足不辣要求")
    if c["taste"] == "spicy" and all(d["spicy"] is not True for d in items):
        errors.append("缺少已确认辣菜")
    return {"pass": not errors, "violations": errors, "price_fen": price}


def _type(d):
    cat, name = d["category"], d["name"]
    if cat == "主食":
        for pattern, key in [(r"杂粮|全谷", "grain"), ("红薯", "sweet"), ("玉米", "corn")]:
            if re.search(pattern, name):
                return key
        return "rice"
    if cat == "套餐":
        return "mixed"
    if cat == "蔬菜":
        return "veg"
    for pattern, key in [(r"鸡(?!蛋)|鸭", "chicken"), ("鱼", "fish"),
                         (r"牛|猪|肉", "beef"), ("蛋", "egg")]:
        if re.search(pattern, name):
            return key
    return "tofu"


def _nutrition(items):
    if any(d["origin"] != "demo" for d in items):
        return {**dict.fromkeys(NUTRIENTS), "unit": "g", "method": "unknown"}
    ranges = [RANGES[_type(d)] for d in items]
    values = {key: [sum(row[i][end] for row in ranges) for end in (0, 1)]
              for i, key in enumerate(NUTRIENTS)}
    return {**values, "unit": "g", "method": "template_demo"}


GOAL_REASONS = {
    "strength": "力量训练日优先有已知鱼禽肉、蛋或豆制品线索的配菜",
    "activity": "活动日优先可单独辨识的主食与蔬菜组合",
    "balanced": "日常餐优先谷薯、蔬菜及可辨识的豆蛋鱼肉搭配",
}


def _preference(items, goal):
    side = [d for d in items if d["category"] == "配菜"]
    protein = any(d["meat"] is True or d["egg"] is True or
                  re.search("豆腐|豆干|香干", d["name"]) for d in side)
    grain = any(re.search("杂粮|全谷|玉米|红薯", d["name"]) for d in items if d["category"] == "主食")
    if goal == "strength":
        return int(protein)
    if goal == "activity":
        return int(len(items) == 3)
    return int(protein) + int(grain)


def plan(payload, dishes=None, *, required_ids=()):
    """Exact feasible-set enumeration for the one-combo or three-slot MVP model."""
    c = _conditions(payload)
    required = set(required_ids)
    dishes = menu() if dishes is None else dishes
    pools = defaultdict(lambda: defaultdict(list))
    for d in dishes:
        if not d["available"] or d["id"] in c["excluded"] or d["price_fen"] > c["budget"]:
            continue
        if c["canteen"] not in ("", "all", "所有食堂", d["canteen"]):
            continue
        if any(d[tag] is not False for tag in c["tags"]):
            continue
        if c["taste"] == "mild" and not allows_mild(d):
            continue
        pools[d["canteen"]][d["category"]].append(d)

    count = 0
    def feasible():
        nonlocal count
        for pool in pools.values():
            triples = itertools.product(*(pool[k] for k in CATEGORIES))
            for items in itertools.chain(((d,) for d in pool["套餐"]), triples):
                price = sum(d["price_fen"] for d in items)
                if price > c["budget"] or c["taste"] == "spicy" and not any(d["spicy"] for d in items):
                    continue
                ids = tuple(d["id"] for d in items)
                if not required.issubset(ids):
                    continue
                count += 1
                # Stable, ordered objectives: preserve prior dishes, goal preference, price, IDs.
                rank = (-len(c["previous"].intersection(ids)), -_preference(items,c["goal"]), price, ids)
                yield rank, items

    plans, checks = [], []
    for rank, items in heapq.nsmallest(3, feasible(), key=lambda x: x[0]):
        ids = list(rank[-1])
        check = validate_plan(ids, payload, dishes, required_ids=required)
        if not check["pass"]:
            raise RuntimeError("生成结果与独立校验不一致")
        checks.append(check)
        plans.append({"ids": ids, "title": " · ".join(d["name"] for d in items),
                      "price_fen": check["price_fen"], "items": list(items),
                      "nutrition": _nutrition(items), "reason": GOAL_REASONS[c["goal"]] +
                      "；同等条件下优先保留原餐盘、控制花费。"})
    warnings = ["营养区间使用原型份量模板，仅供演示。"] if any(d["origin"] == "demo" for d in dishes) else ["尚无经核验的配方或称量数据。"]
    if not plans:
        warnings.append("当前预算、食堂、供应及排除条件下没有可行餐盘。")
    return dict(status="ok" if plans else "infeasible", mode="rule", plans=plans,
                candidate_count=count, checks=checks, goal=c["goal"], warnings=warnings,
                objective="按保留原菜数、运动日食物类别偏好、价格、菜品编号依次排序")


def read_verified_menu(path):
    """Validate an intake CSV without touching SQLite."""
    cats = dict(zip(("staple", "protein_side", "vegetable", "combo"), (*CATEGORIES, "套餐")))
    required = {"offering_id", "name_normalized", "canteen_id", "window_id", "source_ids",
                "available_date", "meal_slot", "reviewer_id", "verified_at", "review_state",
                "record_origin", "price_basis", "category", "availability", "price_fen", *TAGS}
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if not required.issubset(fields) or len(set(fields)) != len(fields):
            raise ValueError("CSV 表头缺少必要字段或包含重复字段")
        rows = list(itertools.islice(reader, 501))
    if not 1 <= len(rows) <= 500:
        raise ValueError("每次导入应包含 1–500 条已核验的单餐供餐记录")
    periods = set()
    batch = []
    for n, row in enumerate(rows, 2):
        if None in row or any(v is None for v in row.values()):
            raise ValueError(f"第 {n} 行列数不符")
        row = {k: v.strip() for k, v in row.items()}
        if any(not row[k] for k in required - set(TAGS)) or (
            row.get("review_state"), row.get("record_origin"), row.get("price_basis")
        ) != ("verified", "collected", "serving"):
            raise ValueError(f"第 {n} 行缺少核验依据、供应时段或每份计价")
        if any(len(row[k]) > 100 for k in ("offering_id", "canteen_id")):
            raise ValueError(f"第 {n} 行菜品或食堂编号超过 100 字")
        try:
            day = date.fromisoformat(row["available_date"])
            if day.isoformat() != row["available_date"]:
                raise ValueError("expected YYYY-MM-DD")
            checked_at = datetime.fromisoformat(row["verified_at"].replace("Z", "+00:00"))
            if checked_at.utcoffset() is None:
                raise ValueError("expected timezone")
        except ValueError:
            raise ValueError(f"第 {n} 行日期须为 YYYY-MM-DD，核验时刻须为带时区的 ISO 8601") from None
        cat = cats.get(row.get("category"))
        if not cat or row.get("availability") not in ("available", "sold_out", "unknown"):
            raise ValueError(f"第 {n} 行类别或供应状态不支持")
        if not re.fullmatch(r"[1-9][0-9]{0,5}", row.get("price_fen") or ""):
            raise ValueError(f"第 {n} 行价格需用正整数分表示")
        item = dict(id=row["offering_id"], name=row["name_normalized"], canteen=row["canteen_id"],
                    window=row["window_id"], category=cat, price_fen=int(row["price_fen"]),
                    source=row["source_ids"], origin="collected", available=row["availability"]=="available")
        values = {"true": True, "false": False, "": None, "null": None, "unknown": None}
        for tag in TAGS:
            raw = (row.get(tag) or "").strip().lower()
            if raw not in values:
                raise ValueError(f"第 {n} 行 {tag} 需为 true、false 或 unknown")
            item[tag] = values[raw]
        periods.add((row["available_date"], row["meal_slot"]))
        batch.append(item)
    if len(periods) != 1 or len({d["id"] for d in batch}) != len(batch):
        raise ValueError("请导入单一日期和餐次，供餐编号必须唯一")
    return batch


def import_menu(path):
    """Replace the active snapshot atomically with one verified serving session."""
    batch = read_verified_menu(path)
    with closing(_connect()) as db, db:
        db.execute("DELETE FROM dishes")
        db.executemany(INSERT, batch)
    return len(batch)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="将当前 SQLite 菜单快照替换为已核验的单餐供餐记录")
    action = cli.add_mutually_exclusive_group(required=True)
    action.add_argument("--import-menu", type=Path)
    action.add_argument("--check-menu", type=Path)
    cli.add_argument("--env-file", type=Path)
    args = cli.parse_args()
    try:
        if args.env_file is not None or Path(".env").is_file():
            from .config import load_env
            load_env(args.env_file or ".env")
        if args.check_menu:
            rows = read_verified_menu(args.check_menu)
            print(f"格式通过 {len(rows)} 条，其中 {sum(row['available'] for row in rows)} 条可参与配餐；未写入数据库")
        else:
            print(f"已导入 {import_menu(args.import_menu)} 条供餐记录")
    except (ValueError, csv.Error, OSError, sqlite3.Error) as error:
        cli.exit(1, f"菜单处理失败：{error}\n")
