"""Measure the current enumeration and CP-SAT implementations on the campus database."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import statistics
import time

from services.api import campus_menu, core
from services.api.optimization import solve_cp_sat


def scenarios(dishes):
    for budget in (1000, 1500, 2000, 3000):
        for canteen in ("", *campus_menu.CANTEENS):
            yield f"budget-{budget}-{canteen or 'all'}", {"budget_fen": budget, "canteen": canteen}, dishes
    packages = [item for item in dishes if item["category"] == "套餐"]
    separate = [item for item in dishes if item["category"] != "套餐"]
    for name, pool in (("combo", packages), ("three-slots", separate)):
        yield name, {"budget_fen": 3000}, pool
        yield name + "-家和堂", {"budget_fen": 3000, "canteen": "家和堂"}, pool
    yield "no-solution", {"budget_fen": 1}, dishes
    yield "unknown-egg", {"budget_fen": 3000, "prefs": ["noEgg"]}, dishes


def run(name, conditions, dishes, method, repeat, time_limit_s):
    eligible = campus_menu.solver_candidates(conditions, dishes)
    observation = {"scenario": name, "conditions": conditions, "method": method,
                   "repeat": repeat, "menu_count": len(dishes), "eligible_count": len(eligible)}
    if method == "cp_sat" and len(eligible) > campus_menu.C_OPTIMIZER_MAX_DISHES:
        return dict(observation, status="blocked_size", time_ms=None, plans=[], violations=[])
    start = time.perf_counter()
    try:
        if method == "cp_sat":
            result = solve_cp_sat(conditions, eligible, time_limit_s=time_limit_s)
        else:
            result = core.plan(conditions, dishes)
    except ImportError:
        return dict(observation, status="missing_ortools", time_ms=None, plans=[], violations=[])
    duration_ms = (time.perf_counter() - start) * 1000
    plans, violations = [], []
    for plan in result["plans"]:
        check = core.validate_plan(plan["ids"], conditions, dishes)
        violations.extend(check["violations"])
        if plan["price_fen"] != check["price_fen"]:
            violations.append("配餐金额与菜单复算不符")
        plans.append({"ids": plan["ids"], "title": plan["title"], "price_fen": plan["price_fen"],
                      "canteen": plan["items"][0]["canteen"],
                      "categories": [item["category"] for item in plan["items"]]})
    diagnostic = result.get("diagnostics", {})
    return dict(observation, status=result["status"], time_ms=round(duration_ms, 3),
                plans=plans, violations=violations, termination=diagnostic.get("termination"),
                solver_statuses=diagnostic.get("solver_statuses"))


def summary(observations):
    stats = {}
    for method in ("enumeration", "cp_sat"):
        rows = [row for row in observations if row["method"] == method]
        measured = [row for row in rows if row["time_ms"] is not None]
        meal_cases = [r for r in measured if r["scenario"] not in ("no-solution", "unknown-egg")]
        timings = [row["time_ms"] for row in measured]
        stats[method] = {
            "statuses": dict(Counter(row["status"] for row in rows)),
            "meal_cases_with_plan": sum(bool(r["plans"]) and not r["violations"] for r in meal_cases),
            "meal_cases_measured": len(meal_cases),
            "meal_case_plan_rate": (
                sum(bool(r["plans"]) and not r["violations"] for r in meal_cases) / len(meal_cases)
                if meal_cases else None
            ),
            "hard_constraint_violations": sum(len(row["violations"]) for row in rows),
            "time_ms_median": statistics.median(timings) if timings else None,
            "time_ms_max": max(timings) if timings else None,
        }
    return stats


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--repeat", type=int, default=3)
    cli.add_argument("--cp-time-limit", type=float, default=2)
    cli.add_argument("--require-cp-sat", action="store_true", help="缺依赖或触发容量门禁时让验证失败")
    args = cli.parse_args()
    if args.repeat < 1 or not 0 < args.cp_time_limit <= 60:
        cli.error("--repeat 应为正整数，--cp-time-limit 应在 (0, 60] 秒")
    try:
        dishes = campus_menu.menu()
    except campus_menu.CatalogUnavailable as error:
        cli.error(str(error))
    observations = [
        run(name, conditions, pool, method, attempt, args.cp_time_limit)
        for name, conditions, pool in scenarios(dishes)
        for attempt in range(1, args.repeat + 1)
        for method in ("enumeration", "cp_sat")
    ]
    report = {
        "source": "campus SQLite reference mode",
        "menu_sha256": hashlib.sha256(json.dumps(dishes, ensure_ascii=False, sort_keys=True,
                                                  separators=(",", ":")).encode("utf-8")).hexdigest(),
        "menu_count": len(dishes), "platform": platform.platform(),
        "python": platform.python_version(), "repeat": args.repeat,
        "cp_time_limit_s": args.cp_time_limit,
        "statistics": summary(observations), "observations": observations,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["statistics"], ensure_ascii=False, indent=2))
    print(f"campus menu SHA-256 {report['menu_sha256']}")
    for row in observations:
        if row["method"] == "cp_sat" and row["repeat"] == 1:
            first = row["plans"][0] if row["plans"] else None
            print(json.dumps({
                "scenario": row["scenario"], "eligible": row["eligible_count"],
                "status": row["status"], "first_plan": first, "time_ms": row["time_ms"],
            }, ensure_ascii=False))
    return int(any(row["violations"] or (args.require_cp_sat and row["method"] == "cp_sat"
                                        and row["status"] in ("blocked_size", "missing_ortools"))
                   for row in observations))


if __name__ == "__main__":
    raise SystemExit(main())
