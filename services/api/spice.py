"""Preserve campus spice evidence separately from verified menu facts."""
from collections import defaultdict
import csv
from functools import lru_cache
from pathlib import Path
import unicodedata


LABELS = Path(__file__).resolve().parents[2] / "datasets/menus/menu_spicy_labels_all_20261205.csv"
FIELDS = ("供餐编号", "菜名", "食堂", "辣度", "判断类型", "依据")
VALUES = {"辣": True, "不辣": False, "未知": None}
LEVELS = {"已确认": "confirmed", "参考": "reference", "未知": "unknown"}


def _identity(name):
    return " ".join(unicodedata.normalize("NFKC", name).split())


@lru_cache(maxsize=4)
def load_labels(path=LABELS):
    """Index the checked delivery by ID, retaining original bases for disputes."""
    rows = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if tuple(next(reader, ())) != FIELDS:
            raise ValueError("辣度标签表头不符")
        for number, row in enumerate(reader, 2):
            if len(row) != len(FIELDS):
                raise ValueError(f"辣度标签第 {number} 行列数不符")
            identifier, name, canteen, label, level, basis = row
            if (not all(part.strip() for part in row) or label not in VALUES or level not in LEVELS
                    or (label == "未知") != (level == "未知")):
                raise ValueError(f"辣度标签第 {number} 行取值不符")
            rows[identifier].append((_identity(name), _identity(canteen), LEVELS[level], VALUES[label], basis))
    return rows


def attach(dish, rows):
    name, canteen = _identity(dish["name"]), _identity(dish["canteen"])
    matched = [(level, value, basis) for n, c, level, value, basis in rows.get(dish["id"], ())
               if (n, c) == (name, canteen)]
    known = dish["spicy"]
    if type(known) is bool:
        matched.append(("confirmed", known, f"原菜单人工核验为{'辣' if known else '不辣'}"))
    for level in ("confirmed", "reference", "unknown"):
        choices = [(value, basis) for rank, value, basis in matched if rank == level]
        if choices:
            break
    else:
        level, choices = "unknown", [(None, "无匹配的辣度标签")]
    values = {value for value, _ in choices}
    basis = list(dict.fromkeys(reason for _, reason in choices))
    if len(values) > 1:
        rank = "已确认" if level == "confirmed" else "参考"
        level, value = "unknown", None
        basis.insert(0, f"{rank}辣度证据冲突，等待复核")
    else:
        value = next(iter(values))
    return {**dish, "spicy": value if level == "confirmed" else None,
            "spice_evidence": {"level": level, "value": value, "basis": basis}}


def allows_mild(dish):
    """Apply the same rule in candidate selection and independent checks."""
    fact = dish["spicy"]
    if fact is not None:
        return fact is False
    evidence = dish.get("spice_evidence") or {}
    return evidence.get("level") == "reference" and evidence.get("value") is False
