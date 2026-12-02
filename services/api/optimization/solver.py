"""Bounded exact enumeration and Boolean CP-SAT with the same lexicographic goal."""
from collections import Counter, defaultdict
import itertools
import math
import time

from services.api.core import CATEGORIES, GOAL_REASONS, _preference
from .nutrition import nutrition
from .validation import conditions, validate_dishes, validate_plan


def _cp_module():
    from ortools.sat.python import cp_model
    return cp_model


def _options(time_limit_s, seed=0, threads=1):
    if type(time_limit_s) not in (int, float) or not math.isfinite(time_limit_s) or not 0 < time_limit_s <= 60:
        raise ValueError("time_limit_s 应为 (0,60] 秒")
    if type(seed) is not int or not 0 <= seed <= 2147483647:
        raise ValueError("seed 应为非负 32 位整数")
    if type(threads) is not int or not 1 <= threads <= 8:
        raise ValueError("threads 应为 1 至 8 整数")


def _eligible(d, c):
    return (d["available"] is True and d["id"] not in c["excluded"]
            and d["price_fen"] <= c["budget"]
            and c["canteen"] in ("", "all", "所有食堂", d["canteen"])
            and all(d[t] is False for t in c["tags"])
            and (c["taste"] != "mild" or d["spicy"] is False))


def objective(items, c):
    """A's experiment protocol: lower is better; no nutritional measurements."""
    return (-len(c["previous"].intersection(d["id"] for d in items)),
            -_preference(items, c["goal"]), sum(d["price_fen"] for d in items))


def _ordered(items):
    order = {k: i for i, k in enumerate((*CATEGORIES, "套餐"))}
    return sorted(items, key=lambda d: (order[d["category"]], d["id"]))


def _result(chosen, payload, dishes, c, backend, termination, **metrics):
    plans = []
    for items in chosen:
        items = _ordered(items)
        ids = [d["id"] for d in items]
        check = validate_plan(ids, payload, dishes)
        if not check["pass"]:
            raise RuntimeError("生成结果与独立校验不一致")
        plans.append({"ids": ids, "title": " · ".join(d["name"] for d in items),
                      "items": items, "price_fen": check["price_fen"],
                      "nutrition": nutrition(items),
                      "reason": GOAL_REASONS[c["goal"]] + "；依次优先保留原菜、类别偏好与价格，备选同分时减少重复。"})
    timeout = termination in ("timeout", "feasible_timeout")
    warnings = ["营养区间为 V3 演示模板，非实测。" if any(d["origin"] == "demo" for d in dishes)
                else "无经核验的每份配方营养数据，营养保持未知。"]
    if timeout:
        warnings.append("优化达到时限；现有方案已校验，但未完成全部最优性证明，不能据此判定无解。")
    elif not plans:
        warnings.append("已证明当前预算、供应、食堂和排除条件下无可行餐盘。")
    return {"status": "degraded" if timeout else "ok" if plans else "infeasible",
            "mode": "rule", "plans": plans, "warnings": warnings,
            "events": [{"node": "solve", "status": "failed" if timeout else "completed",
                        "detail": f"{backend}: {termination}；独立校验 {len(plans)} 个餐盘"}],
            "diagnostics": {"backend": backend, "termination": termination,
                            "objectives": [list(objective(p["items"], c)) for p in plans], **metrics}}


def solve_enumeration(payload, dishes, *, time_limit_s=2.0):
    """Streaming exact baseline. Deadline applies to the complete three-plan search."""
    _options(time_limit_s)
    start = time.monotonic()
    deadline = start + time_limit_s
    c, dishes = conditions(payload), validate_dishes(dishes)
    pools = defaultdict(lambda: defaultdict(list))
    for d in sorted(dishes, key=lambda d: d["id"]):
        if _eligible(d, c):
            pools[d["canteen"]][d["category"]].append(d)
    chosen, seen, overlaps = [], set(), Counter()
    count = 0
    termination = "optimal"
    for index in range(3):
        best, best_rank = None, None
        timed_out = False
        for pool in pools.values():
            combos = ((d,) for d in pool["套餐"])
            triples = itertools.product(*(pool[k] for k in CATEGORIES))
            for items in itertools.chain(combos, triples):
                if time.monotonic() >= deadline:
                    timed_out = True
                    break
                ids = tuple(d["id"] for d in items)
                if ids in seen or sum(d["price_fen"] for d in items) > c["budget"]:
                    continue
                if c["taste"] == "spicy" and not any(d["spicy"] is True for d in items):
                    continue
                if index == 0:
                    count += 1
                rank = (*objective(items, c), sum(overlaps[i] for i in ids), ids)
                if best_rank is None or rank < best_rank:
                    best_rank, best = rank, items
            if timed_out:
                break
        if best is not None:
            chosen.append(best)
            ids = tuple(d["id"] for d in best)
            seen.add(ids)
            overlaps.update(ids)
        if timed_out:
            termination = "feasible_timeout" if chosen else "timeout"
            break
        if best is None:
            break
    return _result(chosen, payload, dishes, c, "enumeration", termination,
                   candidate_count=count if termination == "optimal" else None,
                   duration_ms=(time.monotonic()-start)*1000, time_limit_s=time_limit_s)


def solve_cp_sat(payload, dishes, *, time_limit_s=2.0, seed=0, threads=1):
    """Select one combo OR one of each slot, from one canteen, without enumerating triples."""
    _options(time_limit_s, seed, threads)
    start = time.monotonic()
    deadline = start + time_limit_s
    c, dishes = conditions(payload), validate_dishes(dishes)
    cp = _cp_module()
    eligible = [d for d in sorted(dishes, key=lambda d: d["id"]) if _eligible(d, c)]
    model = cp.CpModel()
    x = [model.new_bool_var(f"dish_{i}") for i in range(len(eligible))]
    triple = model.new_bool_var("three_slot_plate")
    for category in CATEGORIES:
        model.add(sum(v for v, d in zip(x, eligible) if d["category"] == category) == triple)
    model.add(sum(v for v, d in zip(x, eligible) if d["category"] == "套餐") == 1-triple)
    canteens = sorted({d["canteen"] for d in eligible})
    y = {can: model.new_bool_var(f"canteen_{i}") for i, can in enumerate(canteens)}
    model.add(sum(y.values()) == 1)
    for v, d in zip(x, eligible):
        model.add(v <= y[d["canteen"]])
    price = sum(v*d["price_fen"] for v, d in zip(x, eligible))
    model.add(price <= c["budget"])
    if c["taste"] == "spicy":
        model.add(sum(v for v, d in zip(x, eligible) if d["spicy"] is True) >= 1)
    keep = sum(v for v, d in zip(x, eligible) if d["id"] in c["previous"])
    # At most one side and one staple exist, so these indicator scores add exactly.
    if c["goal"] == "activity":
        preference = triple
    else:
        protein = sum(v for v, d in zip(x, eligible)
                      if d["category"] == "配菜" and _preference([d], "strength"))
        grain = sum(v for v, d in zip(x, eligible)
                    if d["category"] == "主食" and _preference([d], "balanced"))
        preference = protein if c["goal"] == "strength" else protein + grain
    # keep 0..3; preference 0..2. One higher-priority unit dominates every lower unit.
    primary = ((3-keep)*3 + (2-preference))*(c["budget"]+1) + price
    chosen, overlaps, statuses = [], Counter(), []
    termination = "optimal"
    for index in range(3):
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            termination = "feasible_timeout" if chosen else "timeout"
            break
        overlap = sum(v*overlaps[d["id"]] for v, d in zip(x, eligible))
        # Overlap <= 3*index; this multiplier cannot change the primary ordering.
        model.minimize(primary*(3*index+1) + overlap)
        engine = cp.CpSolver()
        engine.parameters.max_time_in_seconds = remaining
        engine.parameters.num_search_workers = threads
        engine.parameters.random_seed = seed
        status = engine.solve(model)
        statuses.append(engine.status_name(status))
        if status == cp.INFEASIBLE:
            break
        if status == cp.MODEL_INVALID:
            raise RuntimeError("CP-SAT 模型无效: " + model.validate())
        if status not in (cp.OPTIMAL, cp.FEASIBLE):
            termination = "feasible_timeout" if chosen else "timeout"
            break
        selected = [i for i, v in enumerate(x) if engine.value(v)]
        items = [eligible[i] for i in selected]
        chosen.append(items)
        overlaps.update(d["id"] for d in items)
        # Exact no-good: exclude this assignment, allowing either plate size next.
        model.add(sum((1-v) if i in selected else v for i, v in enumerate(x)) >= 1)
        if status == cp.FEASIBLE:
            termination = "feasible_timeout"
            break
    return _result(chosen, payload, dishes, c, "cp_sat", termination,
                   solver_statuses=statuses, seed=seed, threads=threads,
                   time_limit_s=time_limit_s, duration_ms=(time.monotonic()-start)*1000)


def solve(payload, dishes):
    """A's v1 integration entry: CP-SAT preferred; bounded fallback if unavailable."""
    try:
        return solve_cp_sat(payload, dishes)
    except ImportError:
        result = solve_enumeration(payload, dishes)
        result["warnings"].append("OR-Tools 不可用，本次使用有时限的精确枚举备用方案。")
        result["events"].insert(0, {"node": "cp_sat", "status": "skipped", "detail": "可选 OR-Tools 依赖不可用"})
        return result
