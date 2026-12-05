"""TASK-010 input checks and independent verification against menu facts.

This module does not import a search implementation, candidate filter or model.
The legacy ``all`` / ``所有食堂`` aliases are retained to match A's core adapter;
the documented v1 unrestricted canteen value remains the empty string.
"""
from __future__ import annotations

from copy import deepcopy
import re

from ..spice import allows_mild


CATEGORIES = ("主食", "配菜", "蔬菜")
PREF_TAGS = {"noEgg": "egg", "noMeat": "meat", "noMushroom": "mushroom"}
TAGS = ("spicy", "meat", "egg", "mushroom")
UNRESTRICTED_CANTEENS = ("", "all", "所有食堂")
# Local resource guard, not a public Conditions limit or a promise that every
# menu size meets a particular latency. Campus catalogs exceed intake batches.
MAX_DISHES = 10000
# Match A's explicit fixed-count order units. A complete meal is decided by
# category and price_basis, not whether its label happens to say 份 or 套.
FIXED_UNIT = re.compile(r"(?:[1-9][0-9]{0,2})?[份套个碗盘杯瓶盒只块片根串袋屉笼颗包张]")


def _ids(payload, field):
    value = payload.get(field, [])
    if not isinstance(value, list) or len(value) > 500 or any(
        not isinstance(item, str) or not item.strip() or len(item) > 100
        for item in value
    ):
        raise ValueError(f"{field} 应为最多 500 项的编号或偏好名称列表")
    return set(value)


def conditions(payload):
    """Return validated conditions without mutating or relaxing the request.

    Invalid requests raise ValueError so the service can return INVALID_INPUT.
    IDs absent from a menu are valid exclusions/previous choices (e.g. a
    refreshed supply snapshot); they never create new selectable offerings.
    """
    if not isinstance(payload, dict):
        raise ValueError("配餐条件应为对象")
    budget = payload.get("budget_fen", 2000)
    if type(budget) is not int or not 1 <= budget <= 100000:
        raise ValueError("budget_fen 应为 1 至 100000 的整数分")
    canteen = payload.get("canteen", "")
    if not isinstance(canteen, str) or len(canteen) > 100:
        raise ValueError("食堂名称无效")
    taste = payload.get("taste", "all")
    goal = payload.get("goal", "balanced")
    if not isinstance(taste, str) or taste not in ("all", "mild", "spicy"):
        raise ValueError("口味无效")
    if not isinstance(goal, str) or goal not in ("balanced", "strength", "activity"):
        raise ValueError("运动安排无效")
    prefs = _ids(payload, "prefs")
    if prefs - PREF_TAGS.keys():
        raise ValueError("无法识别的饮食偏好")
    if "text" in payload and (
        not isinstance(payload["text"], str) or len(payload["text"]) > 500
    ):
        raise ValueError("text 应为最多 500 字的字符串")
    return {
        "budget": budget,
        "canteen": canteen,
        "taste": taste,
        "goal": goal,
        "tags": [PREF_TAGS[pref] for pref in sorted(prefs)],
        "excluded": _ids(payload, "excluded_ids"),
        "previous": _ids(payload, "previous_ids"),
    }


def validate_dishes(dishes, *, copy=True):
    """Validate a supplied v1 menu snapshot; copy it unless explicitly disabled.

    Empty menus are permitted and lead to infeasibility. MAX_DISHES is a local
    resource guard for the whole catalog; request ID arrays remain capped at
    500. The integer price upper bound keeps model coefficient arithmetic
    safely bounded; prices above the supported budget remain valid facts.

    Optional price_basis / price_unit metadata may only affirm fixed serving
    or complete-package prices and explicitly fixed-count order units. Weight and unknown units are never converted
    to serving prices. Missing metadata remains compatible with v1 Dish.
    copy=False is an internal read-only path: all facts are still checked,
    and the caller must supply a stable snapshot throughout the operation.
    """
    if not isinstance(dishes, list) or len(dishes) > MAX_DISHES:
        raise ValueError(f"菜单应为最多 {MAX_DISHES} 条供餐记录的列表")
    seen = set()
    for index, dish in enumerate(dishes):
        if not isinstance(dish, dict):
            raise ValueError(f"第 {index + 1} 条供餐记录应为对象")
        for field in ("id", "name", "canteen", "window", "category", "source", "origin"):
            if field not in dish or not isinstance(dish[field], str) or not dish[field].strip():
                raise ValueError(f"第 {index + 1} 条供餐记录缺少有效 {field}")
        if len(dish["id"]) > 100 or len(dish["canteen"]) > 100:
            raise ValueError("菜品编号及食堂名称最多 100 字")
        if dish["id"] in seen:
            raise ValueError("供餐编号必须唯一")
        seen.add(dish["id"])
        if dish["category"] not in (*CATEGORIES, "套餐"):
            raise ValueError("菜品类别无效")
        if dish["origin"] not in ("demo", "collected"):
            raise ValueError("菜品来源类型无效")
        if type(dish.get("price_fen")) is not int or not 1 <= dish["price_fen"] <= 100000000:
            raise ValueError("菜品价格应为 1 至 100000000 的整数分")
        basis = dish.get("price_basis")
        if "price_basis" in dish and (
            basis not in ("serving", "package")
            or basis == "package" and dish["category"] != "套餐"
        ):
            raise ValueError("计价依据须为固定份价或完整套餐价格，不转换称重价格")
        unit = dish.get("price_unit")
        if "price_unit" in dish and (
            not isinstance(unit, str)
            or unit not in ("serving", "package") and FIXED_UNIT.fullmatch(unit) is None
        ):
            raise ValueError("计价单位须为明确固定数量单位，不转换称重价格")
        if type(dish.get("available")) is not bool:
            raise ValueError("供应状态应为布尔值")
        for tag in TAGS:
            if tag not in dish or (dish[tag] is not None and type(dish[tag]) is not bool):
                raise ValueError(f"{tag} 应为布尔值或 null")
    return deepcopy(dishes) if copy else dishes


def validate_plan(ids, payload, dishes, *, required_ids=()):
    """Recheck all hard constraints independently using authoritative prices.

    Invalid conditions or menu facts raise ValueError. Malformed/unknown plan
    IDs return a failed verification, never a partial price for a known subset.
    """
    current = conditions(payload)
    inventory = {dish["id"]: dish for dish in validate_dishes(dishes, copy=False)}
    if not isinstance(ids, (list, tuple)) or not ids or any(
        not isinstance(identifier, str) or identifier not in inventory for identifier in ids
    ):
        return {"pass": False, "violations": ["未知菜品或空餐盘"], "price_fen": 0}

    items = [inventory[identifier] for identifier in ids]
    violations = []
    if not set(required_ids).issubset(ids):
        violations.append("缺少用户明确保留的菜品")
    if len(set(ids)) != len(ids):
        violations.append("重复菜品")
    categories = sorted(dish["category"] for dish in items)
    if categories != sorted(CATEGORIES) and categories != ["套餐"]:
        violations.append("餐盘类别不完整")
    canteens = {dish["canteen"] for dish in items}
    if len(canteens) != 1 or (
        current["canteen"] not in UNRESTRICTED_CANTEENS and current["canteen"] not in canteens
    ):
        violations.append("食堂范围不符")
    price = sum(dish["price_fen"] for dish in items)
    if price > current["budget"]:
        violations.append("超预算")
    if any(dish["available"] is not True for dish in items):
        violations.append("菜品供应未确认")
    if current["excluded"].intersection(ids):
        violations.append("包含已排除菜品")
    if any(dish[tag] is not False for dish in items for tag in current["tags"]):
        violations.append("配料存在或信息未知")
    if current["taste"] == "mild" and any(not allows_mild(dish) for dish in items):
        violations.append("不满足不辣要求")
    if current["taste"] == "spicy" and not any(dish["spicy"] is True for dish in items):
        violations.append("缺少已确认辣菜")
    return {"pass": not violations, "violations": violations, "price_fen": price}
