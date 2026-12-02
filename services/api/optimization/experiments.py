"""TASK-010 reproducible local experiments on public demo and synthetic fixtures.

Run from the repository root with a new output directory. No model calls, database
writes, network access, or E-owned datasets are required. Synthetic fixtures are
algorithm tests and are never claimed to be collected campus menu observations.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from importlib.metadata import PackageNotFoundError, version
import itertools
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time
import uuid

from services.api import core

from .solver import solve_cp_sat, solve_enumeration
from .validation import validate_plan


VERSION = "task010-local-v1"
ROOT = Path(__file__).resolve().parents[3]


def enumeration_evaluate(request):
    """Signature-only adapter for A's TASK-006 experiment runner."""
    return solve_enumeration(request["payload"], request["dishes"])


def cp_sat_evaluate(request):
    """No fallback: a missing CP-SAT dependency must remain visible to evaluation."""
    return solve_cp_sat(request["payload"], request["dishes"], seed=0, threads=1)


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _objective(ids, payload, dishes):
    by_id = {d["id"]: d for d in dishes}
    items = [by_id[i] for i in ids]
    return [-len(set(payload.get("previous_ids", [])) & set(ids)),
            -core._preference(items, payload.get("goal", "balanced")),
            sum(d["price_fen"] for d in items)]


def _synthetic(size):
    """Deterministic, fully labeled test offerings; not estimates of real menus."""
    categories = ("主食", "配菜", "蔬菜")
    rows = []
    for i in range(size):
        category = categories[i % 3]
        rows.append({
            "id": f"synthetic-{size}-{i:03d}",
            "name": ("杂粮饭", "鸡肉", "青菜")[i % 3] if i % 7 else "测试套餐",
            "canteen": "合成食堂A" if i < size // 2 else "合成食堂B",
            "window": "合成测试窗口",
            "category": "套餐" if i % 7 == 0 else category,
            "price_fen": 200 + (i * 137) % 1200,
            "available": True,
            "spicy": i % 5 == 0,
            "meat": category == "配菜",
            "egg": None if i % 11 == 0 else i % 13 == 0,
            "mushroom": None if i % 17 == 0 else False,
            "origin": "demo",
            "source": "TASK-010 deterministic synthetic test fixture; not collected",
        })
    return rows


def datasets():
    """Public V3 demo plus controlled sizes, including exhaustive small samples."""
    demo = list(core._demo_rows())
    yield "v3-demo-27", "public prototype demo", demo
    for size in (6, 12, 60, 150, 300):
        yield f"synthetic-{size}", "deterministic synthetic test fixture", _synthetic(size)


def cases(dishes):
    """Development checks, not E's independently annotated frozen holdout set."""
    baseline = core.plan({}, dishes)
    previous = baseline["plans"][0]["ids"] if baseline["plans"] else []
    variants = [
        ("balanced", {}, dishes),
        ("strength", {"goal": "strength"}, dishes),
        ("activity", {"goal": "activity"}, dishes),
        ("low-budget", {"budget_fen": 1}, dishes),
        ("mild", {"taste": "mild"}, dishes),
        ("no-egg-unknown-excluded", {"prefs": ["noEgg"]}, dishes),
        ("spicy", {"taste": "spicy"}, dishes),
        ("unknown-canteen", {"canteen": "不存在的测试食堂"}, dishes),
        ("retain", {"previous_ids": previous}, dishes),
        ("swap", {"previous_ids": previous, "excluded_ids": previous[:1]}, dishes),
        ("sold-out", {}, [dict(d, available=False) for d in dishes]),
        ("missing-slot", {}, [d for d in dishes if d["category"] not in ("蔬菜", "套餐")]),
    ]
    for name, payload, rows in variants:
        yield {"name": name, "payload": payload, "dishes": rows}


def _exhaustive_reference(payload, dishes):
    """Enumerate all subsets of allowed sizes, independently of solver pools.

    Intended only for the 6/12-row samples. A's validator checks each subset;
    hence this catches candidate-construction and objective-modeling errors while
    retaining A's separately maintained contract interpretation as the oracle.
    """
    best = None
    feasible_count = 0
    ids = [d["id"] for d in dishes]
    for size in (1, 3):
        for chosen in itertools.combinations(ids, size):
            if core.validate_plan(chosen, payload, dishes)["pass"]:
                feasible_count += 1
                objective = _objective(chosen, payload, dishes)
                if best is None or objective < best:
                    best = objective
    return {"status": "ok" if best is not None else "infeasible",
            "objective": best, "feasible_count": feasible_count,
            "method": "all subsets of size 1 or 3 with independent A validator"}


def _reference(payload, dishes, small):
    if small:
        return _exhaustive_reference(payload, dishes)
    result = core.plan(payload, dishes)
    return {"status": result["status"],
            "objective": _objective(result["plans"][0]["ids"], payload, dishes)
            if result["plans"] else None,
            "feasible_count": result["candidate_count"],
            "method": "A exact enumeration baseline, services/api/core.py"}


def _score(result, payload, dishes, reference):
    plans = result.get("plans", [])
    violations = 0
    budget_violations = 0
    for plan in plans:
        ids = plan.get("ids")
        a_check = core.validate_plan(ids, payload, dishes)
        c_check = validate_plan(ids, payload, dishes)
        price_ok = (type(plan.get("price_fen")) is int
                    and plan["price_fen"] == a_check["price_fen"] == c_check["price_fen"])
        violations += int(not (a_check["pass"] and c_check["pass"] and price_ok))
        budget_violations += int(a_check["price_fen"] > payload.get("budget_fen", 2000))
    objective = _objective(plans[0]["ids"], payload, dishes) if plans and not violations else None
    previous = set(payload.get("previous_ids", []))
    retained = len(previous & set(plans[0]["ids"])) if plans else None
    shape_ok = isinstance(plans, list) and bool(plans) == (result.get("status") == "ok")
    state_ok = result.get("status") == reference["status"]
    objective_ok = objective == reference["objective"]
    return {
        "passed": bool(shape_ok and state_ok and not violations and objective_ok),
        "status_ok": state_ok,
        "objective_ok": objective_ok,
        "top_objective": objective,
        "objective_delta": [a - b for a, b in zip(objective, reference["objective"])]
        if objective is not None and reference["objective"] is not None else None,
        "plan_count": len(plans),
        "violating_plans": violations,
        "budget_violating_plans": budget_violations,
        "retained_count": retained,
        "requested_previous_count": len(previous),
        "retention_ratio": retained / len(previous) if previous and retained is not None else None,
    }


def _percentile(values, quantile):
    return sorted(values)[max(0, math.ceil(len(values) * quantile) - 1)] if values else None


def _summarize(observations):
    grouped = defaultdict(list)
    paired = defaultdict(dict)
    for row in observations:
        grouped[(row["dataset"], row["variant"])].append(row)
        paired[(row["dataset"], row["case"], row["repeat"])][row["variant"]] = row
    groups = []
    for (dataset, variant), rows in sorted(grouped.items()):
        values = [row["duration_ms"] for row in rows]
        plans = sum(row["score"].get("plan_count", 0) for row in rows)
        violating = sum(row["score"].get("violating_plans", 0) for row in rows)
        groups.append({"dataset": dataset, "variant": variant, "attempted": len(rows),
                       "passed": sum(row["score"]["passed"] for row in rows),
                       "failed": sum(not row["score"]["passed"] for row in rows),
                       "timeouts": sum(row["status"] == "degraded" for row in rows),
                       "plan_count": plans, "violating_plans": violating,
                       "hard_constraint_violation_rate": violating / plans if plans else None,
                       "budget_violating_plans": sum(row["score"].get("budget_violating_plans", 0) for row in rows),
                       "duration_ms_p50": statistics.median(values),
                       "duration_ms_p95": _percentile(values, .95),
                       "duration_ms_min": min(values), "duration_ms_max": max(values)})
    pair_summary = {"both_passed": 0, "enumeration_only_passed": 0,
                    "cp_sat_only_passed": 0, "neither_passed": 0,
                    "feasible_objective_pairs": 0, "equal_objectives": 0}
    for pair in paired.values():
        a, b = pair["enumeration"], pair["cp_sat"]
        ap, bp = a["score"]["passed"], b["score"]["passed"]
        key = "both_passed" if ap and bp else "enumeration_only_passed" if ap else "cp_sat_only_passed" if bp else "neither_passed"
        pair_summary[key] += 1
        if ap and bp and a["score"].get("top_objective") is not None and b["score"].get("top_objective") is not None:
            pair_summary["feasible_objective_pairs"] += 1
            pair_summary["equal_objectives"] += int(a["score"]["top_objective"] == b["score"]["top_objective"])
    return {"attempted": len(observations), "passed": sum(row["score"]["passed"] for row in observations),
            "failed": sum(not row["score"]["passed"] for row in observations),
            "groups": groups, "paired": pair_summary,
            "limitations": ["Public V3 demo and deterministic synthetic development fixtures only; no E frozen holdout or collected menu.",
                            "Latency is local full solver-call time; reference-oracle calculation is outside timed region.",
                            "No language model API, token, cost, human annotation, or clinical nutrition evaluation.",
                            "Same objective values permit different dish-ID ties; only the first plan objective is compared."]}


def run(output, repeat=3, time_limit_s=5.0):
    # Validate before creating a directory: rejected experiments leave no files.
    # These limits match the public solver options, including rejection of bool.
    if type(repeat) is not int or not 1 <= repeat <= 100:
        raise ValueError("repeat must be an integer in 1..100")
    if (type(time_limit_s) not in (int, float) or not math.isfinite(time_limit_s)
            or not 0 < time_limit_s <= 60):
        raise ValueError("time-limit-s must be finite and in (0, 60]")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    run_id = f"TASK-010-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
    specs = []
    for name, source, rows in datasets():
        for case in cases(rows):
            specs.append(dict(case, dataset=name, dataset_source=source, dataset_size=len(rows)))
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, None
    try:
        ortools = version("ortools")
    except PackageNotFoundError:
        ortools = None
    module_files = sorted(Path(__file__).parent.glob("*.py"))
    manifest = {"run_id": run_id, "timestamp": datetime.now(timezone.utc).isoformat(),
                "version": VERSION, "git_commit": commit, "git_dirty": dirty,
                "python": sys.version, "platform": platform.platform(), "processor": platform.processor(),
                "ortools": ortools, "seed": 0, "threads": 1, "time_limit_s": time_limit_s,
                "repeat": repeat, "cases": len(specs), "dataset_sha256": _digest(specs),
                "file_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in module_files},
                "datasets": [{"name": n, "source": s, "size": len(d), "sha256": _digest(d)} for n, s, d in datasets()],
                "mode": "local", "model_calls": None, "tokens": None, "cost": None,
                "objective": ["negative preserved previous dish count", "negative A goal preference", "price_fen"],
                "observations": "observations.jsonl", "summary": "summary.json"}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    observations = []
    solvers = {"enumeration": solve_enumeration, "cp_sat": solve_cp_sat}
    with (output / "observations.jsonl").open("x", encoding="utf-8") as stream:
        for index, spec in enumerate(specs):
            payload, dishes = spec["payload"], spec["dishes"]
            reference = _reference(payload, dishes, spec["dataset_size"] <= 12)
            for rep in range(repeat):
                order = ("enumeration", "cp_sat") if (index + rep) % 2 == 0 else ("cp_sat", "enumeration")
                for variant in order:
                    kwargs = {"time_limit_s": time_limit_s}
                    if variant == "cp_sat":
                        kwargs.update(seed=0, threads=1)
                    started = time.perf_counter_ns()
                    try:
                        result = solvers[variant](deepcopy(payload), deepcopy(dishes), **kwargs)
                        duration_ms = (time.perf_counter_ns() - started) / 1e6
                        score = _score(result, payload, dishes, reference)
                        error = None
                    except Exception as exc:
                        duration_ms = (time.perf_counter_ns() - started) / 1e6
                        result, score = {"status": "error", "plans": []}, {"passed": False}
                        error = {"type": type(exc).__name__, "message": str(exc)}
                    row = {"run_id": run_id, "dataset": spec["dataset"], "dataset_size": spec["dataset_size"],
                           "dataset_source": spec["dataset_source"], "input_sha256": _digest({"payload": payload, "dishes": dishes}),
                           "case": spec["name"], "repeat": rep, "variant": variant,
                           "duration_ms": duration_ms, "status": result["status"],
                           "diagnostics": result.get("diagnostics"), "score": score, "reference": reference,
                           "top_ids": result["plans"][0]["ids"] if result["plans"] else [], "error": error}
                    observations.append(row)
                    stream.write(_json(row) + "\n")
                    stream.flush()
    summary = dict(_summarize(observations), run_id=run_id)
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New output directory; existing results are never overwritten")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--time-limit-s", type=float, default=5.0)
    args = parser.parse_args(argv)
    try:
        summary = run(args.out, args.repeat, args.time_limit_s)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"run_id": summary["run_id"], "attempted": summary["attempted"],
                      "passed": summary["passed"], "failed": summary["failed"], "out": str(args.out)}, ensure_ascii=False))
    return int(bool(summary["failed"]))


if __name__ == "__main__":
    raise SystemExit(main())
