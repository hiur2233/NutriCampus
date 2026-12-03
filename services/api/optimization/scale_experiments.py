"""TASK-010 bounded paired benchmarks on V3, synthetic scale fixtures or a supplied snapshot.

This runner performs no collection, no model requests and no factual verification
of a caller-supplied menu. ``verified_snapshot`` is a caller declaration, not an
automatic approval. Large fixtures are scored against independent validators and
paired objective/proof results; A's unbounded enumeration is never called.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from html import escape
from importlib.metadata import PackageNotFoundError, version
import json
import math
import os
from pathlib import Path
import platform
import random
import statistics
import subprocess
import sys
import time
import uuid

from services.api import core
from .solver import solve_cp_sat, solve_enumeration
from .validation import validate_dishes, validate_plan


VERSION = "task010-campus-scale-v1"
ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SIZES = (27, 100, 300, 500, 1000, 1479)
PROFILES = ("mixed", "triple-heavy", "combo-heavy")
SNAPSHOT_KINDS = ("verified_snapshot", "campus_reference")


def enum_evaluate(request):
    """TASK-006 adapter; real bounded enumeration, never an unbounded baseline."""
    return solve_enumeration(request["payload"], request["dishes"], time_limit_s=2.0)


def cp_sat_evaluate(request):
    """TASK-006 adapter; direct CP-SAT, no fallback that would hide unavailable dependency."""
    return solve_cp_sat(request["payload"], request["dishes"], time_limit_s=2.0, seed=0, threads=1)


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha(value):
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _synthetic(size, profile="mixed", seed=0):
    """Seeded test data, with known labels, unknown ingredients and sold-out rows.

    Sizes refer to offerings, not distinct recipes or student records. Counts,
    proportions and prices are constructed stress-test parameters and are not
    asserted to describe any real campus. The first six rows include all three
    slots in both canteens so tiny regression samples remain meaningful.
    """
    rng = random.Random(seed)
    names = {"主食": ("白米饭", "杂粮饭", "玉米", "红薯"),
             "配菜": ("鸡肉", "鱼肉", "豆腐", "番茄炒蛋", "清炒土豆"),
             "蔬菜": ("青菜", "西兰花", "胡萝卜"), "套餐": ("测试套餐",)}
    bounds = {"主食": (180, 500), "配菜": (400, 1100), "蔬菜": (250, 650), "套餐": (1000, 2200)}
    combo_fraction = {"mixed": .12, "triple-heavy": .02, "combo-heavy": .70}[profile]
    rows = []
    for index in range(size):
        category = core.CATEGORIES[index // 2] if index < 6 else (
            "套餐" if rng.random() < combo_fraction else rng.choice(core.CATEGORIES))
        name = rng.choice(names[category])
        rows.append({"id": f"scale-{seed}-{profile}-{index:05d}", "name": name,
                     "canteen": "合成测试食堂A" if index % 2 == 0 else "合成测试食堂B",
                     "window": f"合成窗口{index % 12 + 1}", "category": category,
                     "price_fen": rng.randint(*bounds[category]),
                     "available": index < 6 or rng.random() >= .10,
                     "spicy": None if index % 19 == 0 else rng.random() < .25,
                     "meat": None if index % 23 == 0 else name in ("鸡肉", "鱼肉"),
                     "egg": None if index % 11 == 0 else name == "番茄炒蛋",
                     "mushroom": None if index % 17 == 0 else False,
                     "origin": "demo", "source": "TASK-010 seeded synthetic stress fixture; not collected"})
    return rows


def load_snapshot(path, kind):
    """Validate protocol shape only; never infer factual reliability from a label."""
    if kind not in SNAPSHOT_KINDS:
        raise ValueError("snapshot-kind must be verified_snapshot or campus_reference")
    path = Path(path)
    raw = path.read_bytes()
    if len(raw) > 20 * 1024 * 1024:
        raise ValueError("snapshot exceeds 20 MiB")
    value = json.loads(raw)
    rows = value.get("dishes") if isinstance(value, dict) else value
    rows = validate_dishes(rows)
    return {"id": f"snapshot-{path.stem}", "kind": kind, "source": path.name,
            "source_sha256": hashlib.sha256(raw).hexdigest(), "dishes": rows,
            "verification": "caller-declared; protocol shape checked, no human/factual verification performed"}


def make_datasets(sizes=DEFAULT_SIZES, profile="mixed", seed=0, snapshot=None, snapshot_kind=None):
    rows = []
    for size in sizes:
        if size == 27:
            dishes = list(core._demo_rows())
            rows.append({"id": "v3-demo-27", "kind": "demo", "source": "prototype/校园营养搭子-V3.html",
                         "dishes": dishes, "verification": "public prototype demonstration only"})
        else:
            rows.append({"id": f"synthetic-{profile}-{size}", "kind": "synthetic", "source": "seeded generator in scale_experiments.py",
                         "dishes": _synthetic(size, profile, seed),
                         "verification": "constructed test data; no real menu source"})
    if snapshot is not None:
        rows.append(load_snapshot(snapshot, snapshot_kind))
    return rows


def _previous(dishes):
    """Find a simple feasible prior plate without optimizing or enumerating triples."""
    pools = defaultdict(lambda: defaultdict(list))
    for dish in dishes:
        if dish["available"] is True:
            pools[dish["canteen"]][dish["category"]].append(dish)
    for canteen in sorted(pools):
        pool = pools[canteen]
        if all(pool[category] for category in core.CATEGORIES):
            ids = [min(pool[category], key=lambda dish: (dish["price_fen"], dish["id"]))["id"] for category in core.CATEGORIES]
            if core.validate_plan(ids, {}, dishes)["pass"]:
                return ids
        for dish in sorted(pool["套餐"], key=lambda dish: (dish["price_fen"], dish["id"])):
            if core.validate_plan([dish["id"]], {}, dishes)["pass"]:
                return [dish["id"]]
    return []


def scenarios(dishes):
    previous = _previous(dishes)
    canteen = min((dish["canteen"] for dish in dishes), default="不存在的测试食堂")
    return [("balanced", {}), ("strength", {"goal": "strength"}),
            ("activity", {"goal": "activity"}), ("canteen", {"canteen": canteen}),
            ("low-budget", {"budget_fen": 1}), ("noEgg-unknown", {"prefs": ["noEgg"]}),
            ("retain", {"previous_ids": previous}),
            ("swap", {"previous_ids": previous, "excluded_ids": previous[:1]})]


def _objective(ids, payload, dishes):
    inventory = {dish["id"]: dish for dish in dishes}
    items = [inventory[identifier] for identifier in ids]
    return [-len(set(payload.get("previous_ids", [])) & set(ids)),
            -core._preference(items, payload.get("goal", "balanced")),
            sum(dish["price_fen"] for dish in items)]


def score_result(result, payload, dishes):
    """Keep proof, feasibility and completion separate; a timeout is not no-solution."""
    if not isinstance(result, dict) or not isinstance(result.get("plans"), list):
        raise ValueError("solver returned malformed result")
    plans = result["plans"]
    diagnostics = result.get("diagnostics") or {}
    termination = diagnostics.get("termination")
    violations = 0
    over_budget = 0
    checked = []
    for plan in plans:
        ids = plan.get("ids")
        a_check = core.validate_plan(ids, payload, dishes)
        c_check = validate_plan(ids, payload, dishes)
        price_ok = type(plan.get("price_fen")) is int and plan["price_fen"] == a_check["price_fen"] == c_check["price_fen"]
        valid = a_check["pass"] and c_check["pass"] and price_ok
        violations += int(not valid)
        over_budget += int(a_check["price_fen"] > payload.get("budget_fen", 2000))
        checked.append(valid)
    shape_ok = result.get("status") in ("ok", "infeasible", "degraded") and (
        (result["status"] != "ok" or bool(plans)) and (result["status"] != "infeasible" or not plans))
    feasible = bool(plans) and not violations and shape_ok
    primary_optimal = feasible and bool(diagnostics.get("primary_optimal", termination == "optimal"))
    infeasible_proved = shape_ok and not plans and result["status"] == "infeasible" and termination == "optimal"
    completed = shape_ok and not violations and termination == "optimal" and (feasible or infeasible_proved)
    timed_out = termination in ("timeout", "feasible_timeout")
    terminal_class = ("infeasible_proved" if infeasible_proved else "optimal" if completed else
                      "feasible_primary_proved_incomplete" if feasible and primary_optimal else
                      "feasible_unproved" if feasible else "timeout_no_solution" if timed_out else "invalid_or_incomplete")
    previous = set(payload.get("previous_ids", []))
    retained = len(previous & set(plans[0]["ids"])) if feasible else None
    return {"completion_passed": completed, "feasible": feasible, "primary_optimal": primary_optimal,
            "infeasible_proved": infeasible_proved, "timed_out": timed_out, "terminal_class": terminal_class,
            "plan_count": len(plans), "violating_plans": violations, "budget_violating_plans": over_budget,
            "top_objective": _objective(plans[0]["ids"], payload, dishes) if feasible else None,
            "retained_count": retained, "requested_previous_count": len(previous),
            "retention_ratio": retained / len(previous) if previous and retained is not None else None}


def _percentile(values, q):
    return sorted(values)[max(0, math.ceil(len(values) * q) - 1)] if values else None


def _stats(values):
    return {"n": len(values), "mean": statistics.mean(values) if values else None,
            "p50": statistics.median(values) if values else None, "p95": _percentile(values, .95),
            "min": min(values) if values else None, "max": max(values) if values else None}


def _group(rows):
    count = len(rows)
    plans = sum(row["score"].get("plan_count", 0) for row in rows)
    violations = sum(row["score"].get("violating_plans", 0) for row in rows)
    stages = sorted({key for row in rows for key in (row.get("diagnostics") or {}).get("timing_ms", {})})
    numeric_diagnostics = ("eligible_count", "model_candidate_count", "candidate_count", "input_count",
                           "raw_menu_count", "feasible_slot_count", "pruned_count", "reduced_candidate_count",
                           "unknown_ingredient_rejections")
    completed_count = sum(row["score"]["completion_passed"] for row in rows)
    feasible_count = sum(row["score"].get("feasible", False) for row in rows)
    return {"attempted": count, "completion_passed": completed_count,
            "completion_rate": completed_count / count if count else None,
            "feasible_rate": feasible_count / count if count else None,
            "failed_or_incomplete": sum(not row["score"]["completion_passed"] for row in rows),
            "feasible": feasible_count,
            "primary_optimal": sum(row["score"].get("primary_optimal", False) for row in rows),
            "infeasible_proved": sum(row["score"].get("infeasible_proved", False) for row in rows),
            "timeouts": sum(row["score"].get("timed_out", False) for row in rows),
            "errors": sum(row["error"] is not None for row in rows),
            "terminal_classes": dict(Counter(row["score"].get("terminal_class", "error") for row in rows)),
            "plan_count": plans, "violating_plans": violations,
            "hard_constraint_violation_rate": violations / plans if plans else None,
            "budget_violating_plans": sum(row["score"].get("budget_violating_plans", 0) for row in rows),
            "duration_ms": _stats([row["duration_ms"] for row in rows]),
            "retention_ratio": _stats([row["score"]["retention_ratio"] for row in rows if row["score"].get("retention_ratio") is not None]),
            "pruning_policies": sorted({str((row.get("diagnostics") or {}).get("pruning_policy")) for row in rows}),
            "candidate_counts": {key: _stats([(row.get("diagnostics") or {})[key] for row in rows
                                  if type((row.get("diagnostics") or {}).get(key)) is int]) for key in numeric_diagnostics},
            "timing_ms": {stage: _stats([row["diagnostics"]["timing_ms"][stage] for row in rows
                          if isinstance((row.get("diagnostics") or {}).get("timing_ms", {}).get(stage), (int, float))]) for stage in stages}}


def _pairs(rows):
    paired = defaultdict(dict)
    for row in rows:
        paired[(row["dataset"], row["scenario"], row["repeat"])][row["variant"]] = row
    metrics = {"pairs": len(paired), "both_completed": 0, "enumeration_only_completed": 0,
               "cp_sat_only_completed": 0, "neither_completed": 0, "both_feasible": 0,
               "all_feasible_equal_objectives": 0, "both_primary_proved": 0,
               "proved_equal_objectives": 0, "proved_objective_mismatches": 0,
               "proven_feasibility_contradictions": 0, "known_pruning_policy_pairs": 0,
               "pruning_policy_mismatches": 0}
    for pair in paired.values():
        a_policy = (pair["enumeration"].get("diagnostics") or {}).get("pruning_policy")
        b_policy = (pair["cp_sat"].get("diagnostics") or {}).get("pruning_policy")
        if a_policy is not None and b_policy is not None:
            metrics["known_pruning_policy_pairs"] += 1
            metrics["pruning_policy_mismatches"] += int(a_policy != b_policy)
        a, b = pair["enumeration"]["score"], pair["cp_sat"]["score"]
        ap, bp = a["completion_passed"], b["completion_passed"]
        key = "both_completed" if ap and bp else "enumeration_only_completed" if ap else "cp_sat_only_completed" if bp else "neither_completed"
        metrics[key] += 1
        if a.get("feasible") and b.get("feasible"):
            metrics["both_feasible"] += 1
            equal = a["top_objective"] == b["top_objective"]
            metrics["all_feasible_equal_objectives"] += int(equal)
            if a["primary_optimal"] and b["primary_optimal"]:
                metrics["both_primary_proved"] += 1
                metrics["proved_equal_objectives"] += int(equal)
                metrics["proved_objective_mismatches"] += int(not equal)
        metrics["proven_feasibility_contradictions"] += int(
            bool(a.get("infeasible_proved") and b.get("feasible") or b.get("infeasible_proved") and a.get("feasible")))
    return metrics


def summarize(rows):
    groups = defaultdict(list)
    by_scenario = defaultdict(list)
    by_dataset = defaultdict(list)
    for row in rows:
        groups[(row["dataset"], row["kind"], row["size"], row["variant"])].append(row)
        by_scenario[(row["dataset"], row["kind"], row["size"], row["variant"], row["scenario"], row["goal"])].append(row)
        by_dataset[row["dataset"]].append(row)
    overall = _group(rows)
    return {**overall, "paired": _pairs(rows),
            "groups": [dict(_group(items), dataset=k[0], kind=k[1], size=k[2], variant=k[3]) for k, items in sorted(groups.items())],
            "by_scenario": [dict(_group(items), dataset=k[0], kind=k[1], size=k[2], variant=k[3], scenario=k[4], goal=k[5]) for k, items in sorted(by_scenario.items())],
            "paired_by_dataset": {name: _pairs(items) for name, items in sorted(by_dataset.items())},
            "limitations": ["Synthetic stress fixtures do not establish real campus-menu quality or coverage.",
                            "Snapshot kind is caller-declared; this tool does not verify collection permission or factual labels.",
                            "No unbounded enumeration oracle is run on large menus; exact objective agreement is reported only for both-proved pairs.",
                            "Timeouts and errors remain in all attempted denominators; feasible unproved plans are retained separately.",
                            "Durations include input copies and cold import for the first in-process call; no per-run latency is discarded.",
                            "No model calls, nutrition measurements, or E frozen-holdout evaluation occurred."]}


def write_curve(summary, path):
    """Dependency-free exact SVG from observations; p50 and p95 include timeouts."""
    groups = [row for row in summary["groups"] if row["kind"] in ("demo", "synthetic")]
    synthetic_curve = bool(groups)
    if not groups:
        groups = summary["groups"]
    if not groups:
        return
    sizes = sorted({row["size"] for row in groups})
    width, height = 1000, 510
    y_max = max(1, max(row["duration_ms"]["p95"] for row in groups))
    # log1p keeps zero valid and displays both millisecond and second-scale runs.
    def x(size):
        return 85 + (size - min(sizes)) / max(1, max(sizes) - min(sizes)) * 850
    def y(value):
        return 390 - math.log1p(value) / math.log1p(y_max) * 300
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Paired solver benchmark latency by menu size">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Arial,sans-serif" font-size="13" fill="#24324a">',
           '<text x="85" y="28" font-size="20">TASK-010 measured solver latency</text>',
           '<text x="85" y="50">' + ('Public demo + synthetic fixtures' if synthetic_curve else 'Caller-declared supplied snapshots') + '; all scenarios, repeats and timeouts included</text>',
           '<path d="M85 80V390H945" stroke="#586579" fill="none"/>']
    ticks = [0, 1, 5, 10, 50, 100, 500, 1000, 2000, 5000, 10000, 60000]
    for tick in ticks:
        if tick <= y_max:
            yy = y(tick)
            svg.append(f'<path d="M85 {yy:.2f}H945" stroke="#e1e6ee"/><text x="72" y="{yy + 4:.2f}" text-anchor="end">{tick}</text>')
    for size in sizes:
        xx = x(size)
        svg.append(f'<text x="{xx:.2f}" y="414" text-anchor="middle">{size}</text>')
    for variant, color in (("enumeration", "#2465b5"), ("cp_sat", "#c74b37")):
        rows = sorted((row for row in groups if row["variant"] == variant), key=lambda row: row["size"])
        for stat, dash in (("p50", ""), ("p95", ' stroke-dasharray="6 4"')):
            points = " ".join(f'{x(row["size"]):.2f},{y(row["duration_ms"][stat]):.2f}' for row in rows)
            svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"{dash}/>')
            for row in rows:
                value = row["duration_ms"][stat]
                title = escape(f'{variant} {stat}; n={row["attempted"]}; size={row["size"]}; {value:.3f} ms')
                svg.append(f'<circle cx="{x(row["size"]):.2f}" cy="{y(value):.2f}" r="3.5" fill="{color}"><title>{title}</title></circle>')
    svg.extend(['<text x="510" y="443" text-anchor="middle">' + ('Menu offerings (demo at 27; other sizes synthetic; supplied snapshots excluded)' if synthetic_curve else 'Menu offerings (caller-declared snapshot provenance; not automatically verified)') + '</text>',
                '<text x="16" y="240" transform="rotate(-90 16 240)" text-anchor="middle">Full call milliseconds (log1p axis)</text>',
                '<text x="85" y="475" fill="#2465b5">Blue: enumeration</text>',
                '<text x="300" y="475" fill="#c74b37">Red: CP-SAT</text>',
                '<text x="490" y="475">Solid: median; dashed: nearest-rank p95</text>', '</g></svg>'])
    Path(path).write_text("\n".join(svg) + "\n", encoding="utf-8")


def _validate_options(repeat, time_limit_s, sizes, profile, seed, snapshot, snapshot_kind):
    if type(repeat) is not int or not 1 <= repeat <= 100:
        raise ValueError("repeat must be an integer in 1..100")
    if type(time_limit_s) not in (int, float) or not math.isfinite(time_limit_s) or not 0 < time_limit_s <= 60:
        raise ValueError("time-limit-s must be finite and in (0,60]")
    if not isinstance(sizes, (list, tuple)) or not sizes and snapshot is None or any(type(n) is not int or not 1 <= n <= 10000 for n in sizes):
        raise ValueError("sizes must contain integers in 1..10000, or provide a snapshot")
    if len(set(sizes)) != len(sizes):
        raise ValueError("sizes must be unique")
    if profile not in PROFILES or type(seed) is not int or not 0 <= seed <= 2147483647:
        raise ValueError("invalid profile or seed")
    if (snapshot is None) != (snapshot_kind is None) or snapshot_kind is not None and snapshot_kind not in SNAPSHOT_KINDS:
        raise ValueError("snapshot and explicit snapshot-kind must be supplied together")


def _cpu_model():
    value = platform.processor()
    if value:
        return value
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name") and ":" in line:
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return None


def run(output, *, repeat=3, time_limit_s=2.0, sizes=DEFAULT_SIZES, profile="mixed", seed=0, snapshot=None, snapshot_kind=None, prune=True):
    _validate_options(repeat, time_limit_s, sizes, profile, seed, snapshot, snapshot_kind)
    if type(prune) is not bool:
        raise ValueError("prune must be boolean")
    dataset_list = make_datasets(sizes, profile, seed, snapshot, snapshot_kind)
    # Reject wrong-shaped snapshots before any output directory is created.
    for dataset in dataset_list:
        validate_dishes(dataset["dishes"])
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    run_id = f'TASK-010-scale-{datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")}-{uuid.uuid4().hex[:8]}'
    try:
        git_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        git_dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        git_commit, git_dirty = None, None
    try:
        ortools = version("ortools")
    except PackageNotFoundError:
        ortools = None
    files = sorted(Path(__file__).parent.glob("*.py"))
    clock = time.get_clock_info("perf_counter")
    specs = [(dataset, name, payload) for dataset in dataset_list for name, payload in scenarios(dataset["dishes"])]
    manifest = {"version": VERSION, "run_id": run_id, "timestamp": datetime.now(timezone.utc).isoformat(),
                "git_commit": git_commit, "git_dirty": git_dirty, "python": sys.version,
                "platform": platform.platform(), "processor": platform.processor(), "cpu_model": _cpu_model(), "logical_cpus": os.cpu_count(),
                "ortools": ortools, "seed": seed, "threads": 1, "repeat": repeat, "time_limit_s": time_limit_s,
                "profile": profile, "sizes": list(sizes), "mode": "local", "cases": len(specs),
                "clock": {"name": "perf_counter_ns", "resolution_s": clock.resolution, "monotonic": clock.monotonic},
                "objective": ["negative preserved previous dish count", "negative inherited A goal preference", "price_fen"],
                "file_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files},
                "datasets": [{key: value for key, value in dataset.items() if key != "dishes"} |
                             {"size": len(dataset["dishes"]), "normalized_sha256": _sha(dataset["dishes"]),
                              "categories": dict(Counter(dish["category"] for dish in dataset["dishes"])),
                              "available": sum(dish["available"] for dish in dataset["dishes"])} for dataset in dataset_list],
                "input_sha256": _sha([{"dataset": data["id"], "dishes": data["dishes"], "scenario": name, "payload": payload} for data, name, payload in specs]),
                "cold_policy": "first solver call flagged separately from cp_module_imported_before_call; no observations discarded; no automatic claim of fresh process",
                "prune": prune, "pruning_policy": "equivalent_signature_top3" if prune else "none",
                "candidate_count_policy": "candidate_count is never interpreted as full feasible-set size when null; reduced_candidate_count refers to reduced search only",
                "source_snapshot": "runner-source.py", "model_calls": None, "tokens": None, "cost": None}
    (output / "runner-source.py").write_bytes(Path(__file__).read_bytes())
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    seen = set()
    observations = []
    solvers = {"enumeration": solve_enumeration, "cp_sat": solve_cp_sat}
    with (output / "observations.jsonl").open("x", encoding="utf-8") as stream:
        for index, (dataset, scenario, payload) in enumerate(specs):
            dishes = dataset["dishes"]
            for repetition in range(repeat):
                order = ("enumeration", "cp_sat") if (index + repetition) % 2 == 0 else ("cp_sat", "enumeration")
                for variant in order:
                    first_call = variant not in seen
                    seen.add(variant)
                    kwargs = {"time_limit_s": time_limit_s, "prune": prune}
                    if variant == "cp_sat":
                        kwargs.update(seed=seed, threads=1)
                    cp_imported = "ortools.sat.python.cp_model" in sys.modules
                    start = time.perf_counter_ns()
                    try:
                        result = solvers[variant](deepcopy(payload), deepcopy(dishes), **kwargs)
                        duration_ms = (time.perf_counter_ns() - start) / 1e6
                        score = score_result(result, payload, dishes)
                        error = None
                    except Exception as exc:
                        duration_ms = (time.perf_counter_ns() - start) / 1e6
                        result = {"status": "error", "plans": []}
                        score = {"completion_passed": False, "terminal_class": "error"}
                        error = {"type": type(exc).__name__, "message": str(exc)}
                    row = {"run_id": run_id, "dataset": dataset["id"], "kind": dataset["kind"], "size": len(dishes),
                           "scenario": scenario, "goal": payload.get("goal", "balanced"), "repeat": repetition,
                           "variant": variant, "first_call_in_process": first_call, "duration_ms": duration_ms,
                           "cp_module_imported_before_call": cp_imported,
                           "input_sha256": _sha({"payload": payload, "dishes": dishes}), "status": result["status"],
                           "diagnostics": result.get("diagnostics"), "score": score,
                           "top_ids": result["plans"][0]["ids"] if result["plans"] else [], "error": error}
                    observations.append(row)
                    stream.write(_json(row) + "\n")
                    stream.flush()
    summary = dict(summarize(observations), run_id=run_id)
    summary["failed"] = bool(summary["failed_or_incomplete"] or summary["paired"]["proved_objective_mismatches"] or summary["paired"]["proven_feasibility_contradictions"] or summary["paired"]["pruning_policy_mismatches"])
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_curve(summary, output / "latency.svg")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--time-limit-s", type=float, default=2.0)
    parser.add_argument("--sizes", type=int, nargs="*", default=list(DEFAULT_SIZES))
    parser.add_argument("--profile", choices=PROFILES, default="mixed")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--snapshot-kind", choices=SNAPSHOT_KINDS)
    parser.add_argument("--no-prune", action="store_true", help="Disable equivalence reduction for both variants; retain all timeout observations")
    args = parser.parse_args(argv)
    try:
        summary = run(args.out, repeat=args.repeat, time_limit_s=args.time_limit_s, sizes=args.sizes,
                      profile=args.profile, seed=args.seed, snapshot=args.snapshot, snapshot_kind=args.snapshot_kind, prune=not args.no_prune)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"run_id": summary["run_id"], "attempted": summary["attempted"],
                      "completed": summary["completion_passed"], "failed_or_incomplete": summary["failed_or_incomplete"],
                      "proved_objective_mismatches": summary["paired"]["proved_objective_mismatches"], "out": str(args.out)}, ensure_ascii=False))
    return int(summary["failed"])


if __name__ == "__main__":
    raise SystemExit(main())
