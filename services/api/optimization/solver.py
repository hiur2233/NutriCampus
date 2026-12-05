"""Shared CP-SAT constraints, frozen research ranking and budget-first product entry."""
from collections import Counter, defaultdict
from copy import deepcopy
import itertools
import math
import sys
import time

from services.api.core import CATEGORIES, GOAL_REASONS, _preference
from ..spice import allows_mild
from .nutrition import nutrition
from .validation import conditions, validate_dishes, validate_plan


def _cp_module():
    from ortools.sat.python import cp_model
    return cp_model


def warmup():
    """Optional A startup hook in the serving process, never a model API call.

    This imports the dependency only; it does not certify a particular solve or
    warm another process. Keep import latency visible rather than a timeout.
    """
    mark = time.perf_counter()
    _cp_module()
    return {"backend": "cp_sat", "dependency_imported": True,
            "import_ms": (time.perf_counter()-mark)*1000}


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
            and (c["taste"] != "mild" or allows_mild(d)))


def objective(items, c):
    """A's experiment protocol: lower is better; no nutritional measurements."""
    return (-len(c["previous"].intersection(d["id"] for d in items)),
            -_preference(items, c["goal"]), sum(d["price_fen"] for d in items))


def _identity(d):
    # Same named offering at another window is not a genuinely new dish.
    return (d["canteen"], d["category"], "".join(d["name"].split()).casefold())


def portfolio_rank(items, c, overlaps, first_price, index):
    """First keeps TASK-006 objective; alternatives span soft budget bands.

    Keep/goal remain ahead of diversity. Targets are 1/3 and 2/3 of the
    headroom above the economy plan; they are never minimum-spend constraints.
    """
    keep, goal, price = objective(items, c)
    if index == 0:
        return (keep, goal, price)
    overlap = sum(overlaps[_identity(d)] for d in items)
    target = 3*first_price + index*(c["budget"]-first_price)
    return (keep, goal, overlap, abs(3*price-target), price)


def _ordered(items):
    order = {k: i for i, k in enumerate((*CATEGORIES, "套餐"))}
    return sorted(items, key=lambda d: (order[d["category"]], d["id"]))


def _prepare(dishes, c, prune, *, required=(), history_count=0):
    """Hard bounds followed by three interchangeable records per signature.

    Exact price is retained; representatives favor distinct semantic names.
    Cheaper records cannot dominate budget-band alternatives, nor can same-name
    IDs imply diversity. Only two prior plates exist at the third selection,
    so three round-robin representatives preserve conditional optimum values.
    The product policy keeps history_count+3 representatives and isolates
    explicit required IDs; each earlier semantic plate occupies at most one
    name per category/signature. Exact price levels are never truncated.
    """
    if type(prune) is not bool:
        raise ValueError("prune 应为布尔值")
    eligible = [d for d in dishes if _eligible(d, c)]
    pools = defaultdict(lambda: defaultdict(list))
    for d in eligible:
        pools[d["canteen"]][d["category"]].append(d)
    feasible = []
    for pool in pools.values():
        feasible.extend(pool["套餐"])
        if not all(pool[k] for k in CATEGORIES):
            continue
        minima = {k: min(d["price_fen"] for d in pool[k]) for k in CATEGORIES}
        floor = sum(minima.values())
        if floor > c["budget"]:
            continue
        if c["taste"] == "spicy" and not any(
            d["spicy"] is True for k in CATEGORIES for d in pool[k]
        ):
            continue
        for k in CATEGORIES:
            feasible.extend(d for d in pool[k]
                            if d["price_fen"] + floor-minima[k] <= c["budget"])
    if prune:
        groups = defaultdict(list)
        for d in feasible:
            key = (d["canteen"], d["category"], d["spicy"] is True,
                   _preference([d], c["goal"]), d["id"] in c["previous"],
                   d["price_fen"], d["id"] in required)
            groups[key].append(d)
        reduced = []
        for group in groups.values():
            identities = defaultdict(list)
            for d in group:
                identities[_identity(d)].append(d)
            # Take distinct names first, then spare IDs round-robin. Only two
            # prior plates can use this category/signature: with >=3 names an
            # unused name always exists; with fewer names the spare IDs preserve
            # no-good alternatives when their overlap counts tie.
            leaders = [sorted(identities[key], key=lambda d: d["id"])
                       for key in sorted(identities)[:history_count+3]]
            representatives = [group[level] for level in range(history_count+3)
                               for group in leaders if len(group) > level][:history_count+3]
            reduced.extend(representatives)
    else:
        reduced = feasible
    facts = {"raw_menu_count": len(dishes), "eligible_count": len(eligible),
             "feasible_slot_count": len(feasible), "model_candidate_count": len(reduced),
             "pruned_count": len(feasible)-len(reduced),
             "pruning_policy": "exact_price_distinct_names_top3" if prune else "none",
             "unknown_ingredient_rejections": sum(
                 any(d[t] is None for t in c["tags"]) for d in dishes),
             "ingredient_eligible_without_budget": sum(
                 _eligible(d, dict(c, budget=1000000000)) for d in dishes),
             "ingredient_scope_count": sum(
                 d["available"] is True and d["id"] not in c["excluded"]
                 and c["canteen"] in ("", "all", "所有食堂", d["canteen"])
                 and (c["taste"] != "mild" or allows_mild(d))
                 for d in dishes)}
    return sorted(reduced, key=lambda d: d["id"]), facts


def _result(chosen, payload, dishes, c, backend, termination, *, proven, timers, started, **metrics):
    verify_started = time.perf_counter()
    plans = []
    for items in chosen:
        items = _ordered(items)
        ids = [d["id"] for d in items]
        check = validate_plan(ids, payload, dishes)
        if not check["pass"]:
            raise RuntimeError("生成结果与独立校验不一致")
        plans.append({"ids": ids, "title": " · ".join(d["name"] for d in items),
                      "items": deepcopy(items), "price_fen": check["price_fen"],
                      "nutrition": nutrition(items),
                      "reason": GOAL_REASONS[c["goal"]] + (
                          "；优先保留原菜及类别偏好的省钱方案。" if not plans else
                          "；优先保留原菜及类别偏好，减少同名菜重复并覆盖预算内不同价位；价位不代表营养优劣。")})
    timers["verification"] = (time.perf_counter()-verify_started)*1000
    timers["total"] = (time.perf_counter()-started)*1000
    timeout = termination in ("timeout", "feasible_timeout")
    warnings = ["营养区间为 V3 演示模板，非实测。" if any(d["origin"] == "demo" for d in dishes)
                else "无经核验的每份配方营养数据，营养保持未知。"]
    if timeout:
        warnings.append("优化达到时限；现有方案已校验，但未完成全部最优性证明，不能据此判定无解。")
    elif not plans:
        warnings.append("已证明当前预算、供应、食堂和排除条件下无可行餐盘。")
        if not metrics.get("eligible_count"):
            warnings.append("没有同时满足单项预算、指定食堂、供应和明确排除条件的菜品。")
        else:
            warnings.append("剩余菜品无法组成预算内的同食堂完整套餐或主食、配菜、蔬菜组合。")
        if metrics.get("unknown_ingredient_rejections"):
            warnings.append("存在配料未知的记录，不能用于满足明确食材排除条件。")
        if (c["tags"] and metrics.get("ingredient_scope_count", 0) > 0
                and metrics.get("ingredient_eligible_without_budget") == 0):
            warnings.append("在指定食堂、供应、排除与口味范围内，没有已确认满足食材忌口的菜品；"
                            "提高预算不能解决配料未核验或明确含禁忌食材的问题，需先核验配料。")
    return {"status": "degraded" if timeout else "ok" if plans else "infeasible",
            "mode": "rule", "plans": plans, "warnings": warnings,
            "events": [{"node": "solve", "status": "failed" if timeout else "completed",
                        "detail": f"{backend}: {termination}；独立校验 {len(plans)} 个餐盘"}],
            "diagnostics": {"backend": backend, "termination": termination,
                            "primary_optimal": bool(proven) and proven[0],
                            "plan_optimal": proven,
                            "infeasibility_proven": not plans and not timeout,
                            "objectives": [list(objective(p["items"], c)) for p in plans],
                            "timing_ms": timers, "duration_ms": timers["total"],
                            "active_duration_ms": timers["total"]-timers["import"], **metrics}}


def solve_enumeration(payload, dishes, *, time_limit_s=2.0, prune=True):
    """Bounded exact baseline with provably equivalent candidate reduction."""
    _options(time_limit_s)
    started = time.perf_counter()
    start = time.monotonic()
    deadline = start + time_limit_s
    c, dishes = conditions(payload), validate_dishes(dishes)
    timers = dict.fromkeys(("import", "validation", "filter", "build", "search", "verification", "total"), 0.0)
    timers["validation"] = (time.perf_counter()-started)*1000
    mark = time.perf_counter()
    candidates, facts = _prepare(dishes, c, prune)
    pools = defaultdict(lambda: defaultdict(list))
    for d in candidates:
        pools[d["canteen"]][d["category"]].append(d)
    timers["filter"] = (time.perf_counter()-mark)*1000
    chosen, seen, overlaps, proven = [], set(), Counter(), []
    count = 0
    termination = "optimal"
    mark = time.perf_counter()
    for index in range(3):
        best, best_rank = None, None
        timed_out = time.monotonic() >= deadline
        for pool in pools.values():
            if timed_out:
                break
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
                rank = (*portfolio_rank(items, c, overlaps,
                        sum(d["price_fen"] for d in chosen[0]) if chosen else 0, index), ids)
                if best_rank is None or rank < best_rank:
                    best_rank, best = rank, items
            if timed_out:
                break
        if best is not None:
            chosen.append(best)
            proven.append(not timed_out)
            ids = tuple(d["id"] for d in best)
            seen.add(ids)
            overlaps.update(_identity(d) for d in best)
        if timed_out:
            termination = "feasible_timeout" if chosen else "timeout"
            break
        if best is None:
            break
    timers["search"] = (time.perf_counter()-mark)*1000
    return _result(chosen, payload, dishes, c, "enumeration", termination,
                   proven=proven, timers=timers, started=started,
                   candidate_count=count if termination == "optimal" and not facts["pruned_count"] else None,
                   reduced_candidate_count=count if termination == "optimal" else None,
                   time_limit_s=time_limit_s, **facts)


def _build_model(cp, eligible, c):
    """Shared hard-constraint model for frozen research and product policies."""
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
    return model, x, price, keep, preference


def solve_cp_sat(payload, dishes, *, time_limit_s=2.0, seed=0, threads=1, prune=True):
    """Select one combo OR one of each slot, from one canteen, without enumerating triples."""
    _options(time_limit_s, seed, threads)
    started = time.perf_counter()
    start = time.monotonic()
    c, dishes = conditions(payload), validate_dishes(dishes)
    timers = dict.fromkeys(("import", "validation", "filter", "build", "search", "verification", "total"), 0.0)
    timers["validation"] = (time.perf_counter()-started)*1000
    mark = time.perf_counter()
    import_was_cached = "ortools.sat.python.cp_model" in sys.modules
    cp = _cp_module()
    timers["import"] = (time.perf_counter()-mark)*1000
    # Dependency initialization is visible in total latency, not charged as a
    # failed search. Validation/filter/model/search still share one active budget.
    deadline = start + time_limit_s + timers["import"]/1000
    mark = time.perf_counter()
    eligible, facts = _prepare(dishes, c, prune)
    timers["filter"] = (time.perf_counter()-mark)*1000
    mark = time.perf_counter()
    model, x, price, keep, preference = _build_model(cp, eligible, c)
    # keep 0..3; preference 0..2. One higher-priority unit dominates every lower unit.
    primary = ((3-keep)*3 + (2-preference))*(c["budget"]+1) + price
    timers["build"] = (time.perf_counter()-mark)*1000
    chosen, overlaps, statuses, proven = [], Counter(), [], []
    termination = "optimal"
    for index in range(3):
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            termination = "feasible_timeout" if chosen else "timeout"
            break
        mark = time.perf_counter()
        overlap = sum(v*overlaps[_identity(d)] for v, d in zip(x, eligible))
        if index == 0:
            model.minimize(primary)
        else:
            first_price = sum(d["price_fen"] for d in chosen[0])
            target = 3*first_price + index*(c["budget"]-first_price)
            price_step = math.gcd(*(d["price_fen"] for d in eligible))
            residue = target % (3*price_step)
            min_gap = min(residue, 3*price_step-residue)
            gap = model.new_int_var(min_gap, 3*c["budget"], f"budget_band_gap_{index}")
            model.add_abs_equality(gap, 3*price-target)
            # Exact lexicographic encoding: keep, goal, semantic overlap,
            # budget-band distance, price. Bounds also hold at max v1 budget.
            tail = gap*(c["budget"]+1) + price
            high = ((3-keep)*3 + (2-preference))*(3*index+1)+overlap
            model.minimize(high)
        engine = cp.CpSolver()
        timers["build"] += (time.perf_counter()-mark)*1000
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            termination = "feasible_timeout" if chosen else "timeout"
            break
        engine.parameters.max_time_in_seconds = remaining
        engine.parameters.num_search_workers = threads
        engine.parameters.random_seed = seed
        # Avoid the measured presolve expansion on duplicate-price catalogs.
        engine.parameters.cp_model_presolve = False
        engine.parameters.cp_model_probing_level = 0
        engine.parameters.linearization_level = 2
        mark = time.perf_counter()
        status = engine.solve(model)
        timers["search"] += (time.perf_counter()-mark)*1000
        if index and status == cp.OPTIMAL:
            # Separate lexicographic stages avoid large weighted coefficients
            # that made the campus catalog slow. Lock only in a clone: overlap
            # changes at the next recommendation.
            mark = time.perf_counter()
            stage = model.clone()
            stage.add(high == engine.value(high))
            stage.minimize(tail)
            timers["build"] += (time.perf_counter()-mark)*1000
            remaining = deadline-time.monotonic()
            if remaining > 0:
                incumbent = engine
                engine = cp.CpSolver()
                engine.parameters.max_time_in_seconds = remaining
                engine.parameters.num_search_workers = threads
                engine.parameters.random_seed = seed
                engine.parameters.cp_model_presolve = False
                engine.parameters.cp_model_probing_level = 0
                engine.parameters.linearization_level = 2
                mark = time.perf_counter()
                status = engine.solve(stage)
                timers["search"] += (time.perf_counter()-mark)*1000
                if status == cp.UNKNOWN:
                    engine, status = incumbent, cp.FEASIBLE
            else:
                status = cp.FEASIBLE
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
        proven.append(status == cp.OPTIMAL)
        overlaps.update(_identity(d) for d in items)
        # Exact no-good: exclude this assignment, allowing either plate size next.
        mark = time.perf_counter()
        selected_set = set(selected)
        model.add(sum((1-v) if i in selected_set else v for i, v in enumerate(x)) >= 1)
        timers["build"] += (time.perf_counter()-mark)*1000
        if status == cp.FEASIBLE:
            termination = "feasible_timeout"
            break
    return _result(chosen, payload, dishes, c, "cp_sat", termination,
                   proven=proven, timers=timers, started=started,
                   solver_statuses=statuses, seed=seed, threads=threads,
                   time_limit_s=time_limit_s, import_was_cached=import_was_cached,
                   model_boolean_variables=len(x)+len({d["canteen"] for d in eligible})+1, **facts)


def solve(payload, dishes, *, recommendation_context=None):
    """Budget-first product entry, with optional caller-owned session context.

    Legacy solve_cp_sat/solve_enumeration remain frozen research entry points.
    A/D must explicitly forward the keyword to enable session rotation/locks.
    """
    from .budget_policy import solve_budget
    try:
        return solve_budget(payload, dishes, backend="cp_sat", recommendation_context=recommendation_context)
    except ImportError:
        result = solve_budget(payload, dishes, backend="enumeration", recommendation_context=recommendation_context)
        result["warnings"].append("OR-Tools 不可用，本次使用有时限的精确枚举备用方案。")
        result["events"].insert(0, {"node": "cp_sat", "status": "skipped", "detail": "可选 OR-Tools 依赖不可用"})
        return result
