"""Recognize only complete, explicit requests before overriding a mistaken clarification."""
from decimal import Decimal
import re
import unicodedata


_AMOUNT = r"(?:[0-9]{1,4}(?:\.[0-9]{1,2})?|[零〇一二两三四五六七八九十]{1,3})"
_UNIT = r"(?:元|块钱?)"
_BUDGET = re.compile(
    rf"(?:请)?(?:把|将)?(?:我)?(?:原来|原有|已确认)?的?(?:{_AMOUNT}\s*{_UNIT})?"
    rf"预算(?:再)?(?:从{_AMOUNT}\s*{_UNIT})?"
    rf"(?:(?:改|调|提高|提|降低|降|压|缩紧|限制|控制)(?:到|至|成|为|在)|上限(?:是|为)|最多|不超过|是|为)?"
    rf"\s*(?P<amount>{_AMOUNT})\s*{_UNIT}(?:以内|以下|为限)?"
)
_SWAP = re.compile(r"(?:请)?(?:(?:换掉|换下)(?P<front>.+)|(?:把)?(?P<back>.+?)(?:换掉|换成另一道(?P<kind>菜|配菜|蔬菜|主食)))")
_PRIOR = re.compile(r"也不要(?:之前|上(?:一)?轮)换掉的(?P<name>.+)")
_KEEP = re.compile(r"(?:请)?保留(?:原来的|原)?(?P<name>.+)")
_SWAP_SLOT = re.compile(r"(?:请)?换(?:另一道|一道|个)(?P<kind>主食|配菜|蔬菜)")
_PREF = re.compile(r"(?:这份|这次|这轮)?(?:不吃|不要|排除|不能吃)(鸡蛋|蛋类|肉|菌菇|蘑菇)")
_FILLER = re.compile(
    r"其他条件不变|(?:请)?(?:帮我)?(?:按新预算)?(?:重新)?"
    r"(?:搭一份(?:餐盘)?|配一份(?:餐盘)?|配一餐|配餐|推荐一份餐盘|推荐一份)"
)
_DIGITS = dict(zip("零一二三四五六七八九", range(10)), 〇=0, 两=2)
_PREF_TAGS = {"鸡蛋": "noEgg", "蛋类": "noEgg", "肉": "noMeat",
              "菌菇": "noMushroom", "蘑菇": "noMushroom"}
_TASTE = {"不要辣": "mild", "不吃辣": "mild", "不辣": "mild", "清淡": "mild", "想吃辣": "spicy"}


class ExplicitConflict(ValueError):
    pass


def _fen(amount):
    if amount[0] in "0123456789":
        return int(Decimal(amount) * 100)
    if amount in _DIGITS:
        return _DIGITS[amount] * 100
    match = re.fullmatch(r"([一二两三四五六七八九]?)十([一二三四五六七八九]?)", amount)
    if match:
        tens, ones = match.groups()
        return (_DIGITS.get(tens, 1) * 10 + _DIGITS.get(ones, 0)) * 100
    return None


def _set_once(updates, key, value):
    if key in updates and updates[key] != value:
        raise ExplicitConflict("本轮给出了相互冲突的条件，请在表单确认后再配餐。")
    updates[key] = value


def _norm(text):
    return unicodedata.normalize("NFKC", text).strip()


def parse_explicit(payload, dishes):
    """Return validated-looking slots and explicit keep IDs, or leave the whole turn to the model."""
    updates, prefs, commands = {}, set(), []
    canteen_clauses = {}
    for canteen in {row["canteen"] for row in dishes}:
        for clause in (canteen, f"在{canteen}吃", f"在{canteen}", f"还是在{canteen}",
                       f"仍然在{canteen}", f"只在{canteen}吃", f"食堂仍然是{canteen}",
                       f"食堂是{canteen}", f"食堂仍是{canteen}"):
            canteen_clauses[_norm(clause)] = canteen
    for clause in re.split(r"[，,。；;！？!?]+", _norm(payload["text"])):
        clause = clause.strip()
        if not clause or _FILLER.fullmatch(clause) or clause == "食堂不变":
            continue
        if match := _BUDGET.fullmatch(clause):
            cents = _fen(match["amount"])
            if cents is None or not 1 <= cents <= 100000:
                return None
            _set_once(updates, "budget_fen", cents)
        elif clause in canteen_clauses:
            _set_once(updates, "canteen", canteen_clauses[clause])
        elif clause in _TASTE:
            _set_once(updates, "taste", _TASTE[clause])
        elif match := _PREF.fullmatch(clause):
            prefs.add(_PREF_TAGS[match[1]])
        elif match := _KEEP.fullmatch(clause):
            commands.append(("keep", match["name"].strip(), None))
        elif match := _SWAP_SLOT.fullmatch(clause):
            commands.append(("swap_slot", match["kind"], None))
        elif match := _SWAP.fullmatch(clause):
            commands.append(("swap", (match["front"] or match["back"]).strip(), match["kind"]))
        elif match := _PRIOR.fullmatch(clause):
            commands.append(("exclude", match["name"].strip(), None))
        else:
            return None

    if "budget_fen" not in updates and not prefs and not any(action != "exclude" for action, _, _ in commands):
        return None

    excluded, kept = set(), set()
    previous = set(payload.get("previous_ids", ()))
    canteen = updates.get("canteen", payload.get("canteen"))
    pool = [row for row in dishes if not canteen or row["canteen"] == canteen]
    for action, name, kind in commands:
        if action == "swap_slot" or (action == "keep" and name in ("主食", "配菜", "蔬菜")):
            matches = [row for row in pool if row["id"] in previous and row["category"] == name]
        else:
            matches = [row for row in pool if _norm(row["name"]) == name]
            if action in ("keep", "swap"):
                on_plate = [row for row in matches if row["id"] in previous]
                if on_plate or action == "keep":
                    matches = on_plate
        if len(matches) > 1:
            raise ExplicitConflict(f"有多道菜符合「{name}」，请确认是哪个档口或餐盘里的哪一道。")
        if not matches:
            if action == "keep":
                raise ExplicitConflict(f"当前餐盘未能确定「{name}」对应的菜品，请确认要保留哪一道。")
            if action == "swap_slot":
                raise ExplicitConflict(f"当前餐盘未能确定要换掉的「{name}」，请确认具体菜品。")
            return None
        if kind not in (None, "菜", matches[0]["category"]):
            raise ExplicitConflict(f"「{name}」与指定的换菜类别不一致，请确认要换哪一道。")
        (kept if action == "keep" else excluded).add(matches[0]["id"])
    if kept & (excluded | set(payload.get("excluded_ids", ()))):
        raise ExplicitConflict("同一道菜同时被要求保留和排除，请确认要保留哪一道。")
    return {"updates": updates, "add_prefs": sorted(prefs), "exclude_ids": sorted(excluded)}, kept
