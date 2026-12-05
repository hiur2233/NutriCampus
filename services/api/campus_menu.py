"""Load a separate, traceable campus reference catalog from collected menu CSVs."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import unicodedata

from . import campus_nutrition, config, core, spice
from .optimization.validation import MAX_DISHES as C_OPTIMIZER_MAX_DISHES


CANTEENS = ("养贤府", "家和堂")
SCHOOL = "浙江工业大学"
NOTICE = "浙江工业大学校园参考菜单。价格和供应情况以食堂实际为准。"
CATEGORIES = dict(zip(("staple", "protein_side", "vegetable", "combo"),
                      (*core.CATEGORIES, "套餐")))
MENU_FIELDS = {"offering_id", "name_normalized", "school_id", "canteen_id", "window_id",
               "category", "price_fen", "price_basis", "meal_slot", "availability",
               "record_origin", "review_state", "source_ids", "reviewer_id", "verified_at",
               *core.TAGS}
SCHEMA = """CREATE TABLE IF NOT EXISTS campus_dishes (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, canteen TEXT NOT NULL, window TEXT NOT NULL,
    category TEXT NOT NULL, price_fen INTEGER NOT NULL CHECK(price_fen > 0),
    source TEXT NOT NULL, review_state TEXT NOT NULL, price_unit TEXT NOT NULL,
    details TEXT NOT NULL
)"""


class CatalogUnavailable(OSError):
    """The selected campus catalog has not been imported or cannot be read."""


def mode():
    value = os.environ.get("NUTRICAMPUS_MENU_MODE", "snapshot").strip()
    if value not in ("snapshot", "demo", "campus"):
        raise ValueError("NUTRICAMPUS_MENU_MODE 须为 snapshot、demo 或 campus")
    return value


def db_path():
    return Path(os.environ.get("NUTRICAMPUS_CAMPUS_DB", core.ROOT / "data/campus.sqlite3"))


def _csv_rows(path, required):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if not required.issubset(fields) or len(fields) != len(set(fields)):
            raise ValueError(f"{Path(path).name} 缺少必要列或表头重名")
        for n, row in enumerate(reader, 2):
            if None in row or None in row.values():
                raise ValueError(f"{Path(path).name} 第 {n} 行列数不符")
            yield n, {key: value.strip() for key, value in row.items()}


def _clean(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


def _verified(row):
    try:
        when = datetime.fromisoformat(row["verified_at"].replace("Z", "+00:00"))
    except ValueError:
        return False
    return bool(row["reviewer_id"]) and when.utcoffset() is not None


def _price_unit(row):
    unit = row.get("price_unit", "")
    if not unit:
        match = re.search(r"(?:^|[；;])计价单位=([^；;]+)", row.get("notes", ""))
        unit = match[1] if match else ("套" if row["price_basis"] == "package" else "份")
    unit = _clean(unit)
    if not re.fullmatch(r"(?:[1-9][0-9]{0,2})?[份套个碗盘杯瓶盒只块片根串袋屉笼颗包张]", unit):
        raise ValueError("计价单位待确认")
    return unit


def _reference(row, sources, locations):
    if row["record_origin"] != "collected":
        raise ValueError("并非校园采集资料")
    if row["review_state"] not in ("verified", "needs_review"):
        raise ValueError("待确认资料整理状态")
    verified = row["review_state"] == "verified"
    if verified and not _verified(row):
        raise ValueError("人工核验依据缺失")
    if row["availability"] not in ("", "unknown", "available"):
        raise ValueError("原记录标记不供应或供应字段异常")
    source_ids = sorted(set(filter(None, re.split(r"[\s,;|，；]+", row["source_ids"]))))
    if not source_ids or not set(source_ids).issubset(sources):
        raise ValueError("缺少已登记的来源")
    canteen_id = row["canteen_id"]
    canteen = locations.get("canteens", {}).get(canteen_id, canteen_id)
    if canteen not in CANTEENS:
        raise ValueError("食堂未匹配")
    if row["school_id"] and row["school_id"] not in locations.get("school_ids", [SCHOOL, "zjut"]):
        raise ValueError("学校未匹配")
    window_id = row["window_id"]
    window = locations.get("windows", {}).get(window_id, window_id)
    name = _clean(row["name_normalized"])
    if not 1 <= len(row["offering_id"]) <= 100 or not name or not window:
        raise ValueError("菜品编号、名称或档口缺失")
    category = CATEGORIES.get(row["category"])
    if not category:
        raise ValueError("分类待确认")
    if category == "主食" and name == "加面":
        raise ValueError("加量项，独立供应未确认")
    if not re.fullmatch(r"[1-9][0-9]{0,5}", row["price_fen"]):
        raise ValueError("缺少有效固定金额")
    basis = row["price_basis"]
    if basis != "serving" and (basis != "package" or category != "套餐"):
        raise ValueError("缺少明确的份价或整套价格")
    tags = dict.fromkeys(core.TAGS)
    if verified:
        known = {"true": True, "false": False, "": None, "null": None, "unknown": None}
        for name_of_tag in core.TAGS:
            token = row[name_of_tag].lower()
            if token not in known:
                raise ValueError("人工核验配料标签格式不符")
            tags[name_of_tag] = known[token]
    return {
        "id": row["offering_id"], "name": name, "canteen": canteen, "window": window,
        "category": category, "price_fen": int(row["price_fen"]), "origin": "collected",
        "source": "；".join(source_ids), "source_ids": source_ids,
        "review_state": row["review_state"], "price_unit": _price_unit(row), "price_basis": basis,
        "school": SCHOOL, "canteen_id": canteen_id, "window_id": window_id,
        "meal_slots": [row["meal_slot"]] if row["meal_slot"] not in ("", "unknown") else [],
        "supply_status": "unknown", "reference_eligible": True, **tags,
    }


def import_catalog(menu_path, sources_path, locations=None, *, path=None):
    """Replace the campus reference catalog in one transaction and retain candidates."""
    target = db_path() if path is None else Path(path)
    legacy = Path(os.environ.get("NUTRICAMPUS_DB", core.ROOT / "data/nutricampus.sqlite3"))
    if target.resolve() == legacy.resolve():
        raise ValueError("校园参考库和原有菜单库须使用独立数据库路径")
    source_ids = set()
    for _, row in _csv_rows(sources_path, {"source_id"}):
        source_id = row["source_id"]
        if not source_id or source_id in source_ids:
            raise ValueError("来源登记表含空白或重复编号")
        source_ids.add(source_id)
    rows = list(_csv_rows(menu_path, MENU_FIELDS))
    # A preferred reviewed duplicate retains the status and tags of its own row.
    rows.sort(key=lambda pair: (pair[1]["review_state"] != "verified", pair[1]["offering_id"]))
    ids = set()
    accepted = {}
    candidates = []
    for number, row in rows:
        try:
            item = _reference(row, source_ids, locations or {})
            if item["id"] in ids:
                raise ValueError("供餐编号重复")
            ids.add(item["id"])
            key = (item["canteen"], item["window_id"], item["name"], item["category"],
                   item["price_fen"], item["price_unit"], _clean(row.get("spec", "")))
            duplicate = accepted.get(key)
            if duplicate is not None:
                duplicate["source_ids"] = sorted(set(duplicate["source_ids"] + item["source_ids"]))
                duplicate["source"] = "；".join(duplicate["source_ids"])
                duplicate["meal_slots"] = sorted(set(duplicate["meal_slots"] + item["meal_slots"]))
                raise ValueError("重复参考项")
            accepted[key] = item
        except ValueError as error:
            candidates.append((number, row["offering_id"], str(error),
                               json.dumps(row, ensure_ascii=False)))
    if not accepted:
        raise ValueError("无可导入的校园参考项，请检查来源、价格、类别和食堂映射")
    target.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(target, timeout=10)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(SCHEMA)
        db.execute("""CREATE TABLE IF NOT EXISTS campus_candidates (
            line_number INTEGER PRIMARY KEY, offering_id TEXT NOT NULL, reason TEXT NOT NULL,
            original TEXT NOT NULL
        )""")
        db.execute("DELETE FROM campus_dishes")
        db.execute("DELETE FROM campus_candidates")
        db.executemany("""INSERT INTO campus_dishes VALUES (
            :id, :name, :canteen, :window, :category, :price_fen,
            :source, :review_state, :price_unit, :details
        )""", (dict(item, details=json.dumps(item, ensure_ascii=False))
               for item in accepted.values()))
        db.executemany("INSERT INTO campus_candidates VALUES (?, ?, ?, ?)", candidates)
    return {"raw": len(rows), "imported": len(accepted), "retained_candidates": len(candidates),
            "candidate_reasons": dict(Counter(reason for _, _, reason, _ in candidates)),
            "by_canteen": {canteen: dict(Counter(
                item["category"] for item in accepted.values() if item["canteen"] == canteen
            )) for canteen in CANTEENS},
            "by_review_state": dict(Counter(item["review_state"] for item in accepted.values()))}


def menu():
    """Supply the existing solvers with reference eligibility as their Boolean flag."""
    try:
        uri = db_path().resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=10)) as db:
            rows = [json.loads(value) for value, in db.execute(
                "SELECT details FROM campus_dishes ORDER BY id"
            )]
    except (sqlite3.Error, ValueError) as error:
        raise CatalogUnavailable("校园参考库不可用，请先导入参考菜单") from error
    if not rows:
        raise CatalogUnavailable("校园参考库没有有效菜单")
    return [dict(item, available=True) for item in rows]


def enriched_menu():
    """Build the API menu with reference data alongside the unchanged catalog."""
    labels = spice.load_labels()
    return [campus_nutrition.attach(spice.attach(item, labels)) for item in menu()]


def solver_candidates(payload, dishes):
    """Remove only dishes that already violate a single-item hard constraint."""
    conditions = core._conditions(payload)
    return [item for item in dishes
            if item["price_fen"] <= conditions["budget"]
            and conditions["canteen"] in ("", "all", "所有食堂", item["canteen"])
            and item["id"] not in conditions["excluded"]
            and all(item[tag] is False for tag in conditions["tags"])
            and (conditions["taste"] != "mild" or spice.allows_mild(item))]


def public_dish(item):
    """Expose unknown actual supply while keeping solver eligibility explicit."""
    return dict(item, available=None)


def main():
    cli = argparse.ArgumentParser(description="从已获准使用的 E 组 CSV 导入校园参考菜单")
    cli.add_argument("--menu", type=Path, required=True)
    cli.add_argument("--sources", type=Path, required=True)
    cli.add_argument("--locations", type=Path, help="食堂、档口和学校编号映射 JSON")
    cli.add_argument("--db", type=Path)
    cli.add_argument("--env-file", type=Path)
    args = cli.parse_args()
    try:
        if args.env_file is not None or Path(".env").is_file():
            config.load_env(args.env_file or ".env")
        locations = json.loads(args.locations.read_text(encoding="utf-8-sig")) if args.locations else {}
        if not isinstance(locations, dict) or any(
            not isinstance(locations.get(key, {}), dict) for key in ("canteens", "windows")
        ) or not isinstance(locations.get("school_ids", []), list):
            raise ValueError("食堂、档口和学校映射格式无效")
        stats = import_catalog(args.menu, args.sources, locations, path=args.db)
    except (OSError, ValueError, csv.Error, sqlite3.Error) as error:
        cli.exit(1, f"校园菜单导入失败：{error}\n")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
