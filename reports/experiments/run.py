"""Run paired AI evaluations without changing the product or formal E-group cases."""
import argparse
from copy import deepcopy
import datetime as dt
import hashlib
from importlib import import_module
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns

from .baseline import Baseline, baseline_cases, enumeration
from .scoring import score


VARIANTS = {
    "intent": ("rules", "llm"),
    "optimization": ("enumeration", "cp_sat"),
    "workflow": ("single_llm", "agent"),
    "rag": ("without_rag", "with_rag"),
    "degradation": ("http", "provider_faults"),
}
ROOT = Path(__file__).resolve().parents[2]
PUBLIC = {
    "intent": ("intent",),
    "optimization": ("status", "plans"),
    "workflow": ("status", "plans", "events"),
    "rag": ("answer", "citations", "abstained"),
    "degradation": ("http_status", "body"),
}
USAGE = ("calls", "input_tokens", "output_tokens", "cost", "currency")
SETTINGS = {"mode", "provider", "model", "prompt_version", "corpus_version", "implementation",
            "seed", "temperature", "max_tokens", "timeout_ms", "attempt_limit", "threads"}


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def validate_dataset(dataset):
    if not isinstance(dataset, dict) or any(
        not isinstance(dataset.get(k), str) or not dataset[k].strip()
        for k in ("version", "source", "split")
    ) or not isinstance(dataset.get("cases"), list) or not dataset["cases"]:
        raise ValueError("数据需包含 version、source、split 和非空 cases")
    seen = set()
    for case in dataset["cases"]:
        if not isinstance(case, dict) or not isinstance(case.get("id"), str) or not case["id"].strip():
            raise ValueError("每个 case 需要非空 id")
        cid = case["id"]
        if cid in seen:
            raise ValueError(f"重复 case id: {cid}")
        seen.add(cid)
        experiment = case.get("experiment")
        if experiment not in VARIANTS or not all(isinstance(case.get(k), dict) for k in ("input", "expected")):
            raise ValueError(f"{cid}: experiment、input 或 expected 无效")
        request, expected = case["input"], case["expected"]
        if experiment == "intent":
            if not isinstance(request.get("text"), str) or not isinstance(expected.get("slots"), dict) or not expected["slots"]:
                raise ValueError(f"{cid}: 意图样例需提供 text 和非空 slots")
        elif experiment in ("optimization", "workflow"):
            if not isinstance(request.get("payload"), dict) or not isinstance(request.get("dishes"), list) or (
                expected.get("status") not in ("ok", "infeasible", "needs_clarification", "degraded")
            ):
                raise ValueError(f"{cid}: 配餐样例需提供 payload、dishes 和状态")
            ids = [d.get("id") for d in request["dishes"] if isinstance(d, dict)]
            if len(ids) != len(request["dishes"]) or any(not isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
                raise ValueError(f"{cid}: 菜单 id 缺失或重复")
            exclusions = expected.get("required_excluded_ids", [])
            if not isinstance(exclusions, list) or any(not isinstance(i, str) or i not in ids for i in exclusions):
                raise ValueError(f"{cid}: required_excluded_ids 须为菜单菜品编号")
        elif experiment == "rag":
            if not isinstance(request.get("question"), str) or not isinstance(expected.get("abstained"), bool) or (
                not isinstance(expected.get("facts"), list)
                or any(not isinstance(group, list) or not group
                       or any(not isinstance(s, str) or not s.strip() for s in group)
                       for group in expected["facts"])
            ):
                raise ValueError(f"{cid}: 知识样例需提供 question、facts 和 abstained")
            for key in ("sources", "forbidden"):
                if not isinstance(expected.get(key), list) or any(
                        not isinstance(s, str) or not s.strip() for s in expected[key]):
                    raise ValueError(f"{cid}: {key} 应为字符串列表")
        elif type(expected.get("http_status")) is not int or not isinstance(expected.get("body"), dict):
            raise ValueError(f"{cid}: 故障样例需提供预期 HTTP 状态和 body")
    return dataset


def public_result(experiment, response):
    if not isinstance(response, dict):
        raise ValueError("adapter output must be an object")
    usage = response.get("usage")
    public_usage = {}
    if isinstance(usage, dict):
        for key in USAGE[:3]:
            value = usage.get(key)
            if type(value) is int and value >= 0:
                public_usage[key] = value
        cost, currency = usage.get("cost"), usage.get("currency")
        if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0 and (
            isinstance(currency, str) and len(currency) == 3 and currency.isalpha() and currency.isupper()
        ):
            public_usage.update(cost=cost, currency=currency)
    result = {k: response[k] for k in PUBLIC[experiment] if k in response}
    if experiment in ("optimization", "workflow") and isinstance(result.get("plans"), list):
        result["plans"] = [
            {k: plan[k] for k in ("ids", "price_fen") if k in plan} if isinstance(plan, dict) else None
            for plan in result["plans"]
        ]
    if experiment == "workflow" and isinstance(result.get("events"), list):
        result["events"] = [
            {"node": e.get("node"), "status": e.get("status")}
            for e in result["events"] if isinstance(e, dict)
        ]
    return result, public_usage


def run_cases(dataset, adapters, modes, repeat):
    for index in range(repeat):
        # Alternate treatment order so one variant is not always the warm one.
        for case in dataset["cases"]:
            experiment = case["experiment"]
            pairs = VARIANTS[experiment]
            for variant in pairs if index % 2 == 0 else reversed(pairs):
                key = f"{experiment}:{variant}"
                record = {"case_id": case["id"], "experiment": experiment, "variant": variant,
                          "repeat": index + 1, "mode": modes.get(key), "status": "blocked"}
                adapter = adapters.get(key)
                if adapter is None:
                    yield {**record, "reason": "adapter_missing"}
                    continue
                if key == "degradation:http" and case["input"].get("fault") == "timeout_double":
                    record["mode"] = "mock"
                start = perf_counter_ns()
                try:
                    # Adapters receive only case input, and cannot mutate the shared snapshot.
                    result, usage = public_result(experiment, adapter(deepcopy(case["input"])))
                    elapsed = (perf_counter_ns() - start) / 1e6
                    metrics = score(experiment, case["input"], case["expected"], result)
                    if experiment == "workflow":
                        events = result.get("events")
                        metrics["event_count"] = len(events) if isinstance(events, list) else None
                    encode(result)
                except Exception as error:
                    yield {**record, "status": "error", "error_type": type(error).__name__,
                           "elapsed_ms": (perf_counter_ns() - start) / 1e6}
                    continue
                yield {**record, "status": "measured", "elapsed_ms": elapsed, "result": result,
                       "scores": metrics, "usage": usage}


def summarize(records):
    variants = {}
    groups = {}
    for row in records:
        key = f"{row['experiment']}:{row['variant']}"
        groups.setdefault(key, []).append(row)
    for key, rows in groups.items():
        measured = [row for row in rows if row["status"] == "measured"]
        attempted = [row for row in rows if row["status"] != "blocked"]
        times = sorted(row["elapsed_ms"] for row in attempted)
        passed = sum(row["scores"]["passed"] for row in measured)
        counts = {}
        usage = {}
        costs = {}
        by_mode = {}
        for row in attempted:
            mode = by_mode.setdefault(row["mode"] or "unclassified", {"attempted": 0, "passed": 0})
            mode["attempted"] += 1
            mode["passed"] += int(row.get("scores", {}).get("passed", False))
        for row in measured:
            for k, v in row["scores"].items():
                if type(v) is int:
                    counts[k] = counts.get(k, 0) + v
            for k, v in row["usage"].items():
                if k in USAGE[:3]:
                    entry = usage.setdefault(k, {"sum": 0, "records": 0})
                    entry["sum"] += v
                    entry["records"] += 1
            if "cost" in row["usage"]:
                u = row["usage"]
                entry = costs.setdefault(u["currency"], {"sum": 0, "records": 0})
                entry["sum"] += u["cost"]
                entry["records"] += 1
        variants[key] = {"scheduled": len(rows), "blocked": len(rows) - len(attempted),
                         "errors": len(attempted) - len(measured), "passed": passed,
                         "pass_rate": passed / len(attempted) if attempted else None,
                         "p50_ms": statistics.median(times) if times else None,
                         "p95_ms": times[math.ceil(len(times) * .95) - 1] if times else None,
                         "counts": counts, "usage": usage, "cost_by_currency": costs,
                         "by_mode": by_mode}
    pairs = {}
    for row in records:
        pairs.setdefault((row["experiment"], row["case_id"], row["repeat"]), {})[row["variant"]] = row
    comparison = {}
    for (experiment, _, _), rows in pairs.items():
        first, second = VARIANTS[experiment]
        a, b = rows[first], rows[second]
        counters = comparison.setdefault(experiment, {"pairs": 0, "both_pass": 0, "first_only": 0,
                                                     "second_only": 0, "neither": 0, "objective_equal": 0,
                                                     "objective_pairs": 0})
        if "blocked" in (a["status"], b["status"]):
            continue
        counters["pairs"] += 1
        pa, pb = (row.get("scores", {}).get("passed", False) for row in (a, b))
        counters["both_pass" if pa and pb else "first_only" if pa else "second_only" if pb else "neither"] += 1
        oa, ob = (row.get("scores", {}).get("top_objective") for row in (a, b))
        if experiment == "optimization" and pa and pb and oa is not None and ob is not None:
            counters["objective_pairs"] += 1
            counters["objective_equal"] += int(oa == ob)
    return {"variants": variants, "comparison": comparison,
            "without_cases": [exp for exp in VARIANTS if exp not in comparison]}


def load_adapters(specs, settings):
    loaded = {}
    for spec in specs:
        key, sep, target = spec.partition("=")
        module, colon, member = target.partition(":")
        group, _, variant = key.partition(":")
        if not sep or not colon or variant not in VARIANTS.get(group, ()) or key in loaded or key in (
            "optimization:enumeration", "degradation:http"
        ):
            raise ValueError(f"无效或重复的适配器：{key}")
        conf = settings.get(key)
        if not isinstance(conf, dict) or set(conf) - SETTINGS or conf.get("mode") not in ("local", "live", "mock") or not all(
            value is None or type(value) in (str, float, int) for value in conf.values()
        ):
            raise ValueError(f"{key} 需要 settings 中的 mode 及合法实验参数")
        if conf["mode"] == "live" and any(not conf.get(k) for k in ("model", "provider", "prompt_version")):
            raise ValueError(f"{key} 实调需记录 provider、model 和 prompt_version")
        adapter = getattr(import_module(module), member, None)
        if not callable(adapter):
            raise ValueError(f"{key} 需要可调用函数")
        loaded[key] = adapter
    if set(settings) != set(loaded):
        raise ValueError("settings 的键应与适配器一一对应")
    return loaded


def revision():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL, timeout=5
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, help="E 组冻结 JSON 数据集，省略时跑演示冒烟")
    parser.add_argument("--out", required=True, type=Path, help="本次运行的新输出目录")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--adapter", action="append", default=[], help="experiment:variant=module:function")
    parser.add_argument("--settings", type=Path, help="每个外部适配器的 mode 与公开配置")
    args = parser.parse_args()
    if not 1 <= args.repeat <= 50:
        parser.error("--repeat 必须为 1 至 50")
    if args.out.exists():
        parser.error("输出目录已存在，请为每次运行指定新目录")
    try:
        settings = read_json(args.settings) if args.settings else {}
        if not isinstance(settings, dict):
            raise ValueError("settings 应为对象")
        encode(settings)
        source_dataset = read_json(args.cases) if args.cases else None
        adapters = load_adapters(args.adapter, settings)
        with Baseline() as baseline:
            dataset = validate_dataset(source_dataset if args.cases else baseline_cases(baseline.menu()))
            dataset_hash = sha(encode(dataset).encode("utf-8"))
            modes = {k: v["mode"] for k, v in settings.items()}
            modes.update({"optimization:enumeration": "local", "degradation:http": "local"})
            adapters.update({"optimization:enumeration": enumeration, "degradation:http": baseline.http})
            records = list(run_cases(dataset, adapters, modes, args.repeat))
        summary = summarize(records)
        created = dt.datetime.now(dt.timezone.utc).isoformat()
        manifest = {"run_id": args.out.name, "timestamp_utc": created, "git_base": revision(),
                    "runner_sha256": {p.name: sha(p.read_bytes()) for p in sorted(Path(__file__).parent.glob("*.py"))},
                    "python": platform.python_version(), "os": platform.platform(), "repeat": args.repeat,
                    "dataset_version": dataset["version"], "dataset_source": dataset["source"],
                    "split": dataset["split"], "dataset_sha256": dataset_hash,
                    "case_count": len(dataset["cases"]), "settings": settings, "adapters": args.adapter,
                    "scope": "supplied_cases" if args.cases else "demo_smoke"}
        args.out.mkdir(parents=True)
        for name, value in (("manifest", manifest), ("summary", summary)):
            (args.out / f"{name}.json").write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (args.out / "observations.jsonl").write_text(
            "".join(encode(row) + "\n" for row in records), encoding="utf-8"
        )
    except (ValueError, OSError, ImportError) as error:
        parser.exit(2, f"实验配置无效：{error}\n")
    measured = sum(r["status"] == "measured" for r in records)
    passed = sum(r.get("scores", {}).get("passed", False) for r in records)
    blocked = sum(r["status"] == "blocked" for r in records)
    print(f"{len(dataset['cases'])} cases, {measured} measured, {passed} passed, {blocked} blocked; {args.out}")
    return int(any(r["status"] != "blocked" and not r.get("scores", {}).get("passed") for r in records))


if __name__ == "__main__":
    sys.exit(main())
