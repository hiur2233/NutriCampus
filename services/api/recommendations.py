"""Public recommendation context and the conditions accepted for a single request."""
from . import core


class ConditionConflict(ValueError):
    """Individually valid conditions that require a user decision."""


def _ids(value, lengths):
    if (not isinstance(value, list) or len(value) not in lengths
            or any(not isinstance(item, str) or not item.strip() or len(item) > 100 for item in value)
            or len(set(value)) != len(value)):
        raise ValueError("近期餐盘或明确保留的菜品编号格式无效")
    return value


def read(payload, dishes):
    raw = payload.get("recommendation_context", {})
    if not isinstance(raw, dict) or set(raw) - {"recent_plan_ids", "required_ids"}:
        raise ValueError("recommendation_context 只接受 recent_plan_ids、required_ids")
    required = _ids(raw.get("required_ids", []), range(4))
    recent = raw.get("recent_plan_ids", [])
    if not isinstance(recent, list) or len(recent) > 20:
        raise ValueError("recent_plan_ids 应为最多 20 盘的数组")
    inventory = {dish["id"]: dish for dish in dishes}
    if any(item not in inventory for item in required):
        raise ValueError("required_ids 包含不在当前菜单的菜品编号")
    history = []
    for plate in recent:
        _ids(plate, (1, 3))
        if not all(item in inventory for item in plate):
            continue
        rows = [inventory[item] for item in plate]
        if (len({row["canteen"] for row in rows}) != 1
                or sorted(row["category"] for row in rows) not in (["套餐"], sorted(core.CATEGORIES))):
            raise ValueError("recent_plan_ids 中的每盘须为同食堂完整餐盘")
        history.append(list(plate))
    return {"required_ids": list(required), "recent_plan_ids": history}


def check_conflict(payload, context, dishes):
    locks = set(context["required_ids"])
    if locks.intersection(payload.get("excluded_ids", [])):
        raise ConditionConflict("同一道菜同时被要求保留和排除，请确认。")
    rows = [dish for dish in dishes if dish["id"] in locks]
    canteens = {dish["canteen"] for dish in rows}
    selected = payload.get("canteen", "")
    if len(canteens) > 1 or (canteens and selected not in ("", "all", "所有食堂", *canteens)):
        raise ConditionConflict("保留菜品与同食堂配餐条件冲突，请确认。")
    categories = {dish["category"] for dish in rows}
    if len(categories) != len(rows) or ("套餐" in categories and len(rows) > 1):
        raise ConditionConflict("保留菜品无法同时组成一个合法餐盘，请确认。")


def confirmed(payload, context):
    conditions = core._conditions(payload)
    return {
        "budget_fen": conditions["budget"],
        "canteen": "" if conditions["canteen"] in ("all", "所有食堂") else conditions["canteen"],
        "taste": conditions["taste"], "goal": conditions["goal"],
        "prefs": sorted(set(payload.get("prefs", []))),
        "excluded_ids": sorted(conditions["excluded"]),
        "required_ids": list(context["required_ids"]),
    }
