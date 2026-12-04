"""Build optional ingredient estimates alongside the preserved rough menu."""
import csv
from pathlib import Path
import re


MENU_DIR = Path(__file__).resolve().parents[1]
INPUT = MENU_DIR / "menu_enrichment_all_rough_20261203.csv"
OUTPUT = MENU_DIR / "menu_ingredient_estimates_20261203.csv"
FIELDS = ("offering_id", "meat_estimate", "egg_estimate")

PLAIN_STAPLES = {"NB-RICE-200", "NB-CONGEE-300", "NB-STEAMED-BUN-100"}
PLANT_TEMPLATES = {"NB-VEGETABLE-150", "NB-TOFU-150", "NB-BEVERAGE-300"}
PLANT_NAMES = re.compile(
    r"素鸡|素鸭|素火腿|豆腐|豆干|干子|干丝|香干|豆浆|千张|腐竹|毛豆|榨菜|酱瓜|"
    r"酸豇豆|酸豆角|雪菜|腌辣椒|腌蒜头|杏鲍菇|三菇|海带|银耳|豆沙|绿豆"
)
VARIABLE_COMPOSITION = re.compile(r"自选|任选|自助|双拼|三拼|拼盘|打包盒|四菜一汤|套餐|组合")
MEAT_PRESENT = re.compile(
    r"荤菜|猪油|荤油|猪扒|牛排|羊排|羊杂|肘子|脆肚|脆骨肠|淀粉肠|烤肠|脆肠|"
    r"叉烧|腊味|卤耳朵|鲍汁|上汤|麻婆豆腐|蚂蚁上树"
)
MEAT_UNCLEAR = re.compile(
    r"汤|羹|鱼香|油酥|蚝油|干锅|回锅|肉味|馄饨|饺|包子|小笼包|炒饭|菜饭|卤汁"
)
PLAIN_DESSERT = re.compile(r"^(?:银耳汤|绿豆汤|红豆汤|冰糖雪梨|芝麻白糖饼)$")
NAMED_BROTH = re.compile(r"^(?:(?:招牌|特色|清炖|滋补|瓦罐)?(?:牛肉|羊肉|鸡|排骨|骨头)汤)$")
EGG_PRESENT = re.compile(r"流沙包|卡仕达|蛋黄|咸蛋|鸡蛋|鸭蛋|皮蛋|酸辣汤")
EGG_UNCLEAR = re.compile(
    r"鸡排|猪排|鱼排|肉排|鸡柳|炸|天妇罗|丸|肠|火腿|锅贴|馄饨|饺|包|"
    r"炒饭|炒面|炒粉|拌面|汤面|面条|面/粉|年糕|饼|糕|酥|油条|汤|羹"
)


def estimate(row):
    name = row["name_normalized"]
    template = row["nutrition_template_id"]
    # A plant-based dish name can still contain a separately named meat ingredient.
    meat_name = re.sub(r"素鸡|素鸭|素火腿", "", name)
    plant = template in PLANT_TEMPLATES or bool(PLANT_NAMES.search(name))
    variable = bool(VARIABLE_COMPOSITION.search(name))
    named_meat = row["contains_meat"] == "true" or bool(MEAT_PRESENT.search(meat_name))
    if named_meat:
        meat = "likely_present"
    elif template and (name.startswith("素食") or PLAIN_DESSERT.fullmatch(name)):
        meat = "likely_absent"
    elif variable or not template or MEAT_UNCLEAR.search(name):
        meat = "unknown"
    elif plant or template in PLAIN_STAPLES or template == "NB-EGG-150":
        meat = "likely_absent"
    else:
        meat = "unknown"

    if row["contains_egg"] == "true" or EGG_PRESENT.search(name):
        egg = "likely_present"
    elif PLAIN_DESSERT.fullmatch(name) or NAMED_BROTH.fullmatch(name):
        egg = "likely_absent"
    elif variable or not template or EGG_UNCLEAR.search(name.replace("包菜", "卷心菜")):
        egg = "unknown"
    elif plant or template in PLAIN_STAPLES or named_meat:
        egg = "likely_absent"
    else:
        egg = "unknown"

    return {"offering_id": row["offering_id"], "meat_estimate": meat, "egg_estimate": egg}


def main():
    with INPUT.open(encoding="utf-8-sig", newline="") as handle:
        rows = [estimate(row) for row in csv.DictReader(handle)]
    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
