"""Attach bundled estimates to the matching campus reference records."""
from copy import deepcopy
import csv
from functools import lru_cache
import re
import unicodedata

from .core import NUTRIENTS, ROOT


DATA = ROOT / "datasets/menus"
METHOD = "reference_template_estimate"
REFERENCE_WARNING = "营养区间按参考份量估算，资料不足项显示未知。"
UNSPECIFIED_RECIPE = re.compile(r"自选|任选|双拼|三拼|拼盘|套餐|组合|汤|羹|馅")


def _name(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


@lru_cache(maxsize=1)
def _catalog():
    with (DATA / "menu_ingredient_estimates_20261203.csv").open(encoding="utf-8-sig", newline="") as stream:
        ingredients = {
            row["offering_id"]: {key: row[f"{key}_estimate"] for key in ("meat", "egg")}
            for row in csv.DictReader(stream, strict=True)
        }
    records = {}
    with (DATA / "menu_enrichment_all_rough_20261203.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, strict=True):
            dish_id = row["offering_id"]
            key = (dish_id, _name(row["name_normalized"]), row["canteen_id"], row["window_id"],
                   int(row["price_fen"]) if row["price_fen"].isdigit() else None, row["price_basis"])
            details = {}
            if row["nutrition_method"] == METHOD:
                ranges = {key: [int(row[f"{key}_g_low"]), int(row[f"{key}_g_high"])] for key in NUTRIENTS}
                serving = int(row["nutrition_reference_serving_g"])
                quality = row["nutrition_estimate_quality"]
                if (serving <= 0 or any(not 0 <= low <= high for low, high in ranges.values())
                        or quality not in ("reference_template", "broad_category_fallback")):
                    raise ValueError("校园营养估算区间或参考份量无效")
                details["nutrition"] = {**ranges, "unit": "g", "method": METHOD,
                                        "reference_serving_g": serving, "quality": quality}
            if dish_id in ingredients:
                mushroom = "unknown"
                if row["contains_mushroom"] == "true":
                    mushroom = "likely_present"
                elif (row["nutrition_estimate_quality"] == "reference_template"
                      and not UNSPECIFIED_RECIPE.search(row["name_normalized"])):
                    mushroom = "likely_absent"
                details["ingredient_reference"] = {**ingredients[dish_id], "mushroom": mushroom}
            records[key] = details
    return records


def attach(item):
    key = (item["id"], item["name"], item.get("canteen_id"), item.get("window_id"),
           item["price_fen"], item.get("price_basis"))
    return {**item, **deepcopy(_catalog().get(key, {}))}


def for_plan(items):
    """Calculate from the selected inventory rows after price and condition checks."""
    if not items or not all(item.get("reference_eligible") is True for item in items):
        return None
    estimates = [item.get("nutrition") for item in items]
    if not all(estimate and estimate.get("method") == METHOD for estimate in estimates):
        return None
    return {
        **{key: [sum(item[key][bound] for item in estimates) for bound in (0, 1)] for key in NUTRIENTS},
        "unit": "g",
        "method": METHOD,
        "quality": ("broad_category_fallback" if any(estimate["quality"] == "broad_category_fallback"
                                                   for estimate in estimates) else "reference_template"),
    }
