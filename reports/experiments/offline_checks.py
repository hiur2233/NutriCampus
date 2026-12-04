"""TASK-006 additions for the frozen holdout. Never opens a provider connection."""
import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from importlib.metadata import version
import json
import platform
from pathlib import Path
from threading import Thread
from time import perf_counter_ns
from unittest.mock import patch

from agents import experiments, rag, workflow
from agents.model import ModelClient
from services.api import campus_menu, core, knowledge, model_context
from services.api.integrations import Integrations
from services.api.optimization import solve, validate_plan, warmup
from services.api.optimization.budget_policy import solve_budget
from services.api.server import APIHandler

from .run import ROOT, encode, read_json, revision, run_cases, sha, summarize, validate_dataset
from .scoring import score


CASES = ROOT / "experiments/cases"
INPUTS = ("development_v1.json", "holdout_v1.json", "runtime_holdout_v1.json",
          "REFERENCE_ANSWER_REVIEW_20261203.json")
LOCK = "FOOD-20261202-0012"
EXCLUDE = "FOOD-20261202-0001"
SHORT_DEADLINE_S = 0.000001


@dataclass(frozen=True)
class Fault:
    case_id: str
    path: str
    mode: str
    expected_status: str
    node: str
    node_status: str
    expected_model_attempts: int = 0


FAULTS = (
    Fault("api_timeout", "/api/chat", "mock", "degraded", "Supervisor", "failed", 1),
    Fault("invalid_model_json", "/api/chat", "mock", "degraded", "Supervisor", "failed", 1),
    Fault("infeasible_budget", "/api/plan", "local", "infeasible", "solve", "completed"),
    Fault("solver_deadline", "/api/plan", "local", "degraded", "solve", "failed"),
    Fault("review_rejection", "/api/chat", "mock", "degraded", "Review", "failed", 2),
    Fault("enumeration_fallback", "/api/plan", "mock", "ok", "optimizer", "failed"),
)


def controlled_transport(fault, req, _timeout):
    body = json.loads(req.data)
    prompt = body["messages"][0]["content"]
    if fault.case_id == "api_timeout":
        raise TimeoutError("controlled provider timeout")
    if fault.case_id == "invalid_model_json":
        content = "{broken"
    elif prompt == workflow.REVIEW_PROMPT:
        content = encode({"reasons": ["约 300 千卡。"] * len(
            json.loads(body["messages"][1]["content"])["plans"])})
    else:
        content = encode({"updates": {}, "add_prefs": [], "exclude_ids": [],
                          "needs_clarification": False})
    return encode({"choices": [{"message": {"content": content}}]}).encode("utf-8")


def failed_solver(_payload, _dishes, **_options):
    raise RuntimeError("controlled optimizer failure")


def fault_result(fault, menu):
    model = ModelClient(env={"NUTRICAMPUS_ENABLE_LIVE": "1", "MODEL_BASE_URL": "https://model.invalid",
                             "MODEL_API_KEY": "fixture-only", "TEXT_MODEL_ID": "offline-fixture"},
                        transport=partial(controlled_transport, fault))
    solver = solve
    if fault.case_id == "solver_deadline":
        solver = partial(solve_budget, time_limit_s=SHORT_DEADLINE_S)
    elif fault.case_id == "enumeration_fallback":
        solver = failed_solver

    class Handler(APIHandler):
        menu_mode = "campus"
        integrations = Integrations(solver, validate_plan, model_context.run_with_context, live=True)

        def menu_snapshot(self):
            return menu

        def log_message(self, *_args):
            pass

    request = {"budget_fen": 3000, "canteen": "家和堂", "taste": "all", "excluded_ids": [EXCLUDE],
               "recommendation_context": {"required_ids": [LOCK]}}
    if fault.path == "/api/chat":
        request["text"] = "预算30元，家和堂，帮我配一餐。"
    if fault.case_id == "infeasible_budget":
        request["budget_fen"] = 1
        request.pop("recommendation_context")

    with patch.object(workflow, "ModelClient", return_value=model), \
            patch("services.api.server.config.text_model_configured", return_value=True), \
            ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=8)
        start = perf_counter_ns()
        try:
            connection.request("POST", fault.path, encode(request).encode("utf-8"),
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            status = response.status
            body = json.loads(response.read())
            elapsed = (perf_counter_ns() - start) / 1e6
        finally:
            connection.close()
            server.shutdown()
            worker.join()

    expected = {"http_status": 200, "body": {"status": fault.expected_status, "mode": "rule"}}
    result = {"http_status": status, "body": body}
    scores = score("degradation", request, expected, result)
    plans = body.get("plans", [])
    required = request.get("recommendation_context", {}).get("required_ids", [])
    violations = 0
    for plan in plans:
        validated = core.validate_plan(plan["ids"], request, menu, required_ids=required)
        violations += int(not validated["pass"] or validated["price_fen"] != plan["price_fen"])
    failed_event = any(e["node"] == fault.node and e["status"] == fault.node_status
                       for e in body.get("events", []))
    confirmed = body.get("confirmed_conditions") or {}
    conditions_match = (confirmed.get("budget_fen") == request["budget_fen"]
                        and confirmed.get("canteen") == request["canteen"]
                        and confirmed.get("excluded_ids") == request["excluded_ids"]
                        and confirmed.get("required_ids") == required)
    termination_match = fault.case_id != "solver_deadline" or body.get("termination") == "timeout"
    scores.update(event_ok=failed_event, constraints_ok=conditions_match, termination_ok=termination_match,
                  plan_count=len(plans), violations=violations,
                  model_attempts_ok=len(model.records) == fault.expected_model_attempts)
    scores["passed"] = (scores["passed"] and failed_event and conditions_match and termination_match
                        and bool(plans) == (fault.expected_status == "ok") and violations == 0
                        and scores["model_attempts_ok"])
    return {"case_id": fault.case_id, "experiment": "degradation", "variant": "provider_faults",
            "repeat": 1, "mode": fault.mode, "status": "measured", "elapsed_ms": elapsed,
            "request": request, "expected": expected, "result": result, "scores": scores,
            "usage": {"calls": 0}, "fixture_model_attempts": len(model.records)}


def bm25_extract(data):
    return knowledge.answer(data["question"], client=ModelClient(env={}))


def supplement(rows, cases, corpus):
    by_id = {case["id"]: case for case in cases}
    for row in rows:
        if row["status"] != "measured":
            continue
        case = by_id[row["case_id"]]
        row["expected"] = case["expected"]
        if row["experiment"] == "intent":
            expected = case["expected"]["slots"]
            row["request"] = {"text": case["input"]["text"], "payload": case["input"].get("payload")}
            row["scores"]["complex"] = len(expected) >= 3
            row["scores"]["unexpected_slots"] = sorted(set(row["result"]["intent"]) - set(expected))
        else:
            question = case["input"]["question"]
            row["request"] = {"question": question}
            allowed = not (rag.SCOPE.search(question) or knowledge.UNVERIFIED_MENU_FACT.search(question))
            row["retrieved_ids"] = [item["id"] for item in rag.retrieve(question, corpus)] if allowed else []
            row["scores"]["supported_citations"] = all(
                id_ in row["retrieved_ids"] for id_ in row["result"]["citations"])
            row["retrieval_gate_open"] = allowed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--db", type=Path, required=True, help="已导入的 1197 条校园参考 SQLite")
    args = parser.parse_args()
    if args.out.exists() or not args.db.is_file():
        parser.error("输出目录须为新路径，SQLite 必须已存在")

    inputs = {name: read_json(CASES / name) for name in INPUTS}
    for name in INPUTS[:3]:
        validate_dataset(inputs[name])
    holdout, runtime = (inputs[name] for name in INPUTS[1:3])
    menu_cases = [case for case in holdout["cases"] if case["experiment"] == "intent"]
    rag_cases = [case for case in runtime["cases"] if case["experiment"] == "rag"]
    selected = menu_cases + rag_cases
    with patch.dict("os.environ", {"NUTRICAMPUS_CAMPUS_DB": str(args.db.resolve()),
                                   "NUTRICAMPUS_ENABLE_LIVE": "0"}):
        campus = campus_menu.enriched_menu()
        if len(campus) != 1197:
            raise ValueError("校园参考菜单校验失败")
        warmup()
        corpus = knowledge.load_corpus()
        if len(corpus) != 9:
            raise ValueError("正式知识库版本校验失败")
        adapters = {"intent:rules": experiments.intent_rules, "rag:with_rag": bm25_extract}
        rows = list(run_cases({"cases": selected}, adapters, dict.fromkeys(adapters, "local"), 1))
        supplement(rows, selected, corpus)
        for fault in FAULTS:
            fault_started = perf_counter_ns()
            try:
                rows.append(fault_result(fault, campus))
            except Exception as exc:
                rows.append({"case_id": fault.case_id, "experiment": "degradation",
                             "variant": "provider_faults", "repeat": 1, "mode": fault.mode,
                             "status": "error", "elapsed_ms": (perf_counter_ns() - fault_started) / 1e6,
                             "error_type": type(exc).__name__})

    # The six targeted fault scenarios have one treatment each. Keep the original
    # five-case baseline in its existing run rather than scheduling a dummy pair.
    paired_rows = [row for row in rows if row["experiment"] != "degradation"]
    summary = summarize(paired_rows)
    fault_rows = [row for row in rows if row["experiment"] == "degradation"]
    summary["faults"] = {"scenarios": len(fault_rows), "modes": dict(Counter(r["mode"] for r in fault_rows)),
                         "passed": sum(r.get("scores", {}).get("passed", False) for r in fault_rows),
                         "errors": sum(r["status"] == "error" for r in fault_rows)}
    manifest = {"run_id": args.out.name, "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "git_base": revision(), "python": platform.python_version(), "os": platform.platform(),
                "ortools": version("ortools"), "repeat": 1, "provider_requests": 0,
                "warmup": "OR-Tools before all measurements", "cp_sat_default_limit_s": 2,
                "cp_sat_fault_limit_s": SHORT_DEADLINE_S, "seed": 0, "threads": 1,
                "campus_count": len(campus), "campus_snapshot_sha256": sha(encode(campus).encode("utf-8")),
                "corpus_count": len(corpus), "corpus_sha256": sha(knowledge.CORPUS.read_bytes()),
                "input_files": {name: sha((CASES / name).read_bytes()) for name in INPUTS},
                "runner_sha256": sha(Path(__file__).read_bytes()),
                "scorer_sha256": sha(Path(__file__).with_name("scoring.py").read_bytes()),
                "selected_ids": [case["id"] for case in selected] + [fault.case_id for fault in FAULTS]}
    args.out.mkdir(parents=True)
    for name, data in (("manifest", manifest), ("summary", summary)):
        (args.out / f"{name}.json").write_text(encode(data) + "\n", encoding="utf-8", newline="\n")
    (args.out / "observations.jsonl").write_text("".join(encode(row) + "\n" for row in rows),
                                                encoding="utf-8", newline="\n")
    total = Counter(row["status"] for row in rows)
    passed = sum(row.get("scores", {}).get("passed", False) for row in rows)
    print(f'{passed}/{total["measured"] + total["error"]} attempted passed, '
          f'{total["blocked"]} blocked, {total["error"]} errors. {args.out}')
    return int(passed != total["measured"] + total["error"])


if __name__ == "__main__":
    raise SystemExit(main())
