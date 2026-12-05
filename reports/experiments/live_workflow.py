"""Run the final frozen TASK-006 workflow comparison from the local terminal."""
import argparse
from collections import Counter
from datetime import datetime
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch
from urllib import error, request

from agents import experiments, model, workflow
from services.api.integrations import Integrations
from services.api.optimization import warmup

from .live_first import (
    BALANCE_FLOOR, CHINA, DEADLINE, FRAMING_MARGIN, MAX_INPUT, MAX_OUTPUT, MODEL, RESERVE,
    BudgetStop, Ledger, allow_official_requests, append_json, balance, local_configuration,
    message_bytes,
)
from .run import ROOT, encode, read_json, revision, run_cases, sha, summarize, validate_dataset


BASE = "e1085453c902de80511fab37025f3fee885e28db"
HOLDOUT = ROOT / "experiments/cases/holdout_v1.json"
HOLDOUT_SHA = "4d56400fa446951f299141d8cd167693d982af9353a5bba7d6af10aa95a1d715"
OUT = ROOT / "test-results/task006-live-workflow-20261205"
REQUEST_LIMIT = 42
BUDGET = Decimal("1.38")
ARMS = {"single_llm": experiments.workflow_single_llm, "agent": experiments.workflow_agent}
STAGES = {experiments.SINGLE_PROMPT: "single", workflow.SUPERVISOR_PROMPT: "supervisor",
          workflow.REVIEW_PROMPT: "review"}


def preflight():
    frozen = ["agents", "services/api", "experiments/cases", "reports/experiments/run.py",
              "reports/experiments/scoring.py"]
    result = subprocess.run(["git", "diff", "--quiet", BASE, "--", *frozen], cwd=ROOT,
                            stderr=subprocess.DEVNULL, timeout=10)
    if result.returncode != 0:
        raise ValueError("Git checkout differs from the approved workflow baseline")
    if sha(HOLDOUT.read_bytes()) != HOLDOUT_SHA:
        raise ValueError("Frozen holdout hash differs")
    cases = [case for case in validate_dataset(read_json(HOLDOUT))["cases"] if case["experiment"] == "workflow"]
    expected = Counter(case["expected"]["status"] for case in cases)
    if expected != {"needs_clarification": 11, "ok": 2, "infeasible": 1}:
        raise ValueError("Frozen workflow case count differs")
    largest = 0
    for case in cases:
        payload, dishes = experiments._input(case["input"])
        if len(dishes) != 27:
            raise ValueError("The workflow experiment requires the frozen demo menu")
        data = {"conditions": payload, "menu": dishes}
        largest = max(largest, *(message_bytes(p, data) for p in
                                 (experiments.SINGLE_PROMPT, workflow.SUPERVISOR_PROMPT)))
    if largest + FRAMING_MARGIN > MAX_INPUT or REQUEST_LIMIT * RESERVE > BUDGET:
        raise ValueError("Approved input or total reserve bound exceeded")
    return cases, {"workflow_base": BASE, "checkout_sha": revision(), "holdout_sha256": HOLDOUT_SHA,
                   "scorer_sha256": sha(Path(__file__).with_name("scoring.py").read_bytes()),
                   "runner_sha256": sha(Path(__file__).read_bytes()), "model": MODEL, "thinking": "disabled",
                   "temperature": "provider default", "timeout_s": DEADLINE, "max_output_tokens": MAX_OUTPUT,
                   "max_input_tokens": MAX_INPUT, "max_prompt_utf8_bytes": largest, "repeat": 1, "retries": 0,
                   "expected": dict(expected), "request_limit": REQUEST_LIMIT, "authorized_cny": str(BUDGET),
                   "planned_reserve_cny": str(REQUEST_LIMIT * RESERVE), "balance_floor_cny": str(BALANCE_FLOOR)}


class WorkflowLedger(Ledger):
    def __init__(self, directory):
        super().__init__(directory, request_limit=REQUEST_LIMIT, budget=BUDGET)
        self.arm = ""
        self.sent = set()

    def reserve(self, req, timeout):
        messages = json.loads(req.data).get("messages", [])
        stage = STAGES.get(messages[0].get("content")) if messages else None
        key = (self.case, stage)
        allowed = stage == "single" if self.arm == "single_llm" else stage in ("supervisor", "review")
        if (not allowed or key in self.sent
                or stage == "review" and (self.case, "supervisor") not in self.sent):
            self.halt = "unexpected_or_repeated_workflow_stage"
            raise BudgetStop(self.halt)
        self.variant = f"workflow:{self.arm}:{stage}"
        reservation = super().reserve(req, timeout)
        self.sent.add(key)
        return reservation


def observed_result(row, case, calls, tools_used, stop):
    row.update(provider_attempts=[c["attempt"] for c in calls], solver_results=tools_used,
               expected_status=case["expected"]["status"])
    provider_errors = [c["variant"].rsplit(":", 1)[-1] for c in calls if c["status"] != "json_received"]
    row["provider_error_stages"] = provider_errors
    result = row.get("result", {})
    events = result.get("events", [])
    checked_recovery = (result.get("status") == "degraded" and bool(result.get("plans"))
                        and any(e["node"] == "Review" and e["status"] == "failed" for e in events)
                        and row["scores"].get("violations") == 0)
    row["review_recovery"] = checked_recovery
    row["review_failed"] = any(e["node"] == "Review" and e["status"] == "failed" for e in events)
    if not calls and stop:
        row.update(status="blocked", reason=stop)
    elif provider_errors and row["status"] == "measured" and not checked_recovery:
        row["fallback_scores"] = row.pop("scores")
        row.update(status="error", error_type="ProviderRequestFailed")
    return row


def execute(cases, info, env, directory, before):
    directory.mkdir(parents=True, exist_ok=False)
    append_json(directory / "manifest.json", {**info, "mode": "live",
                "started_bjt": datetime.now(CHINA).isoformat(), "balance_before": before})
    ledger = WorkflowLedger(directory)
    original_plan = Integrations.plan
    tool_results = []

    def plan(integrations, conditions, dishes):
        result = original_plan(integrations, conditions, dishes)
        tool_results.append({field: result.get(field) for field in ("status", "backend", "termination")})
        return result

    rows = []
    proxy = SimpleNamespace(Request=request.Request, build_opener=ledger.wrap)
    modes = {f"workflow:{arm}": "live" for arm in ARMS}
    with patch.object(model, "request", proxy), patch.object(Integrations, "plan", plan), patch.object(
            experiments, "_client", lambda: model.ModelClient(env=env, timeout=DEADLINE)), patch.dict(
                os.environ, {"NUTRICAMPUS_OPTIMIZER_MODULE": "services.api.optimization"}):
        for case in cases:
            ledger.case = case["id"]
            adapters = {}
            for arm, handler in ARMS.items():
                def treatment(data, arm=arm, handler=handler):
                    ledger.arm = arm
                    return handler(data)
                if not ledger.halt:
                    adapters[f"workflow:{arm}"] = treatment

            call_cursor, tool_cursor = len(ledger.calls), len(tool_results)
            for row in run_cases({"cases": [case]}, adapters, modes, 1):
                row = observed_result(row, case, ledger.calls[call_cursor:], tool_results[tool_cursor:], ledger.halt)
                call_cursor, tool_cursor = len(ledger.calls), len(tool_results)
                rows.append(row)
                append_json(directory / "observations.jsonl", row)
                print(row["case_id"], row["variant"], row["status"], row.get("result", {}).get("status"), flush=True)

    paid = [c for c in ledger.calls if c["fee_cny"] is not None]
    known = sum((Decimal(c["fee_cny"]) for c in paid), Decimal(0))
    unknown = ledger.reservations - len(paid)
    result = summarize(rows)
    try:
        after = balance(env["MODEL_API_KEY"])
    except (error.URLError, TimeoutError, OSError, ValueError, KeyError, StopIteration):
        after = {"available": False}
    result["live_run"] = {"requests": ledger.reservations, "halt": ledger.halt, "mode": "live",
                          "request_stages": dict(Counter(c["variant"] for c in ledger.calls)),
                          "http_200": sum(c["http_status"] == 200 for c in ledger.calls),
                          "input_tokens_known": sum((c["usage"] or {}).get("prompt_tokens", 0) for c in ledger.calls),
                          "output_tokens_known": sum((c["usage"] or {}).get("completion_tokens", 0) for c in ledger.calls),
                          "unknown_fee_requests": unknown, "fees_known_cny": str(known),
                          "fees_upper_bound_cny": str(known + unknown * RESERVE),
                          "reserved_cny": str(ledger.reservations * RESERVE), "balance_after": after,
                          "review_failures": sum(row["review_failed"] for row in rows),
                          "checked_review_recoveries": sum(row["review_recovery"] for row in rows)}
    append_json(directory / "summary.json", result)
    print(encode(result["live_run"]), flush=True)
    return int(any(row["status"] != "measured" or not row["scores"]["passed"] for row in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--env-file", type=Path)
    args = parser.parse_args()
    cases, info = preflight()
    info["cp_sat_preflight"] = warmup()
    if not args.execute:
        print(encode(info))
        return 0
    if not args.env_file or OUT.exists():
        parser.error("Execution requires --env-file and an unused experiment directory")
    env = local_configuration(args.env_file)
    sys.addaudithook(allow_official_requests)
    before = balance(env["MODEL_API_KEY"])
    if not before["available"] or Decimal(before["cny"]) - BUDGET < BALANCE_FLOOR:
        raise RuntimeError("Insufficient balance for the authorized batch and retained reserve")
    print("BATCH_START", encode({"balance_before": before, "reserve_cny": info["planned_reserve_cny"]}), flush=True)
    return execute(cases, info, env, OUT, before)


if __name__ == "__main__":
    raise SystemExit(main())
