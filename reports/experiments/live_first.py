"""Run the authorized first TASK-006 paired benchmark using DeepSeek Flash."""
import argparse
from collections import Counter
from contextlib import contextmanager, nullcontext
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
import json
import os
import sys
from pathlib import Path
import subprocess
from time import perf_counter_ns
from types import SimpleNamespace
from unittest.mock import patch
from urllib import error, request

from agents import experiments, model, rag
from services.api import config, knowledge

from .run import ROOT, VARIANTS, encode, read_json, revision, run_cases, sha, summarize, validate_dataset


HOST = "https://api.deepseek.com"
MODEL = "deepseek-flash"
POST = HOST + "/chat/completions"
MODEL_LIMIT = 21
BUDGET = Decimal("0.70")
BALANCE_FLOOR = Decimal("2.50")
MAX_INPUT = 10_000
FRAMING_MARGIN = 512
MAX_OUTPUT = 1_600
MILLION = Decimal(1_000_000)
RESERVE = (2 * MAX_INPUT + 8 * MAX_OUTPUT) / MILLION
CHINA = timezone(timedelta(hours=8))
DEADLINE = 15
MAX_BODY = 1_048_577
CASES = ROOT / "experiments/cases"
ARCHIVED_OFFLINE = ROOT / "reports/experiments/results/task006-formal-offline-20261205/attempt-02/manifest.json"


class BudgetStop(RuntimeError):
    """A request was stopped before it reached the provider."""


class BufferedReply(BytesIO):
    def __init__(self, body, status):
        super().__init__(body)
        self.status = status

    def getcode(self):
        return self.status


def allow_official_requests(event, args):
    if event == "urllib.Request" and (args[0], args[3]) not in (
        (HOST + "/user/balance", "GET"), (POST, "POST")
    ):
        raise BudgetStop("unexpected_network_destination")


def read_jsonl(path):
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_json(path, data):
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(encode(data) + "\n")


def load_selected():
    expected = read_json(ARCHIVED_OFFLINE)
    for name, digest in expected["input_files"].items():
        if sha((CASES / name).read_bytes()) != digest:
            raise ValueError(f"Frozen input hash changed: {name}")
    if sha(knowledge.CORPUS.read_bytes()) != expected["corpus_sha256"]:
        raise ValueError("Frozen corpus hash changed")
    intent = validate_dataset(read_json(CASES / "holdout_v1.json"))["cases"]
    runtime = validate_dataset(read_json(CASES / "runtime_holdout_v1.json"))["cases"]
    intents = [case for case in intent if case["experiment"] == "intent"]
    questions = [case for case in runtime if case["experiment"] == "rag"]
    corpus = knowledge.load_corpus()
    if (len(intents), len(questions), len(corpus)) != (6, 8, 9):
        raise ValueError("Unexpected experiment sizes")
    paired = []
    byte_max = 0
    for case in intents:
        payload, dishes = experiments._input(case["input"])
        if len(dishes) != 27:
            raise ValueError("Intent control should receive the frozen 27-dish context")
        byte_max = max(byte_max, message_bytes(experiments.SUPERVISOR_PROMPT,
                                              {"conditions": payload, "menu": dishes}))
    for case in questions:
        question = case["input"]["question"]
        allowed = not rag.SCOPE.search(question)
        snippets = rag.retrieve(question, corpus) if allowed else []
        paired.append({"case_id": case["id"], "without_rag": int(allowed),
                       "with_rag": int(bool(snippets)), "retrieved": [s["id"] for s in snippets]})
        if allowed:
            evidence = [{key: row[key] for key in ("id", "title", "summary", "scope")} for row in snippets]
            byte_max = max(byte_max, message_bytes(rag.ANSWER_PROMPT,
                                                  {"question": question, "evidence": evidence}))
    count = len(intents) + sum(row["without_rag"] + row["with_rag"] for row in paired)
    if count != MODEL_LIMIT or byte_max + FRAMING_MARGIN > MAX_INPUT or RESERVE * count > BUDGET:
        raise ValueError("Frozen cases exceed the approved budget or expected count")
    return intents + questions, {"expected_posts": count, "max_message_utf8_bytes": byte_max,
                                 "rag_schedule": paired, "input_sha256": expected["input_files"],
                                 "corpus_sha256": expected["corpus_sha256"]}


def message_bytes(system, data):
    return len(system.encode("utf-8")) + len(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def local_configuration(path):
    config.load_env(path)
    if (os.environ.get("MODEL_BASE_URL", "").rstrip("/") != HOST
            or os.environ.get("MODEL_PROVIDER") != "deepseek"
            or os.environ.get("TEXT_MODEL_ID") != MODEL
            or not os.environ.get("MODEL_API_KEY", "").strip()):
        raise ValueError("Official DeepSeek Flash configuration is required")
    return {"MODEL_API_KEY": os.environ["MODEL_API_KEY"], "MODEL_BASE_URL": HOST,
            "MODEL_PROVIDER": "deepseek", "TEXT_MODEL_ID": MODEL, "NUTRICAMPUS_ENABLE_LIVE": "1"}


def balance(key):
    req = request.Request(HOST + "/user/balance", headers={"Authorization": "Bearer " + key})
    with request.build_opener(model.NoRedirect()).open(req, timeout=12) as stream:
        data = json.load(stream)
    item = next(row for row in data["balance_infos"] if row["currency"] == "CNY")
    return {"available": data["is_available"], "cny": item["total_balance"],
            "checked_at": datetime.now(CHINA).isoformat()}


def price(info, time):
    inputs, outputs = info.get("prompt_tokens"), info.get("completion_tokens")
    if not all(type(value) is int and value >= 0 for value in (inputs, outputs)):
        return None, None, None
    hit = info.get("prompt_cache_hit_tokens")
    miss = info.get("prompt_cache_miss_tokens")
    verified_split = all(type(v) is int and v >= 0 for v in (hit, miss)) and hit + miss == inputs
    if not verified_split:
        hit, miss = 0, inputs
    hour = time.hour
    peak = time.weekday() < 5 and (9 <= hour < 12 or 14 <= hour < 18)
    fee = (Decimal("0.02") * hit + miss + 4 * outputs) / MILLION
    return str(fee * (2 if peak else 1)), ("peak_conservative" if peak else "off_peak"), verified_split


class Ledger:
    def __init__(self, out, *, request_limit=MODEL_LIMIT, budget=BUDGET):
        self.out = out
        self.request_limit = request_limit
        self.budget = budget
        self.case = ""
        self.variant = ""
        self.reservations = 0
        self.calls = []
        self.halt = None

    def wrap(self, *handlers):
        if len(handlers) != 1 or not isinstance(handlers[0], model.NoRedirect):
            raise BudgetStop("redirect_policy")
        opener = request.build_opener(*handlers)
        return SimpleNamespace(open=lambda req, timeout: self.open(opener, req, timeout))

    def reserve(self, req, timeout):
        options = json.loads(req.data)
        messages = options.get("messages", [])
        ok = (req.get_method() == "POST" and req.full_url == POST
              and options.get("model") == MODEL and options.get("max_tokens") == MAX_OUTPUT
              and options.get("thinking") == {"type": "disabled"} and timeout == DEADLINE
              and options.get("response_format") == {"type": "json_object"}
              and [item.get("role") for item in messages] == ["system", "user"]
              and all(isinstance(item.get("content"), str) for item in messages))
        if not ok:
            self.halt = "request_contract"
        used = sum(len(item["content"].encode("utf-8")) for item in messages) if ok else 0
        if used + FRAMING_MARGIN > MAX_INPUT:
            self.halt = "input_budget"
        if self.reservations >= self.request_limit or (self.reservations + 1) * RESERVE > self.budget:
            self.halt = "call_or_fee_budget"
        if self.halt:
            raise BudgetStop(self.halt)
        self.reservations += 1
        reserved = {"attempt": self.reservations, "case_id": self.case, "variant": self.variant,
                    "model": MODEL, "utf8_message_bytes": used, "reserved_cny": str(RESERVE)}
        append_json(self.out / "reservations.jsonl", reserved)
        return reserved

    def open(self, opener, req, timeout):
        record = self.reserve(req, timeout)
        started = datetime.now(CHINA)
        begin = perf_counter_ns()
        record.update(started_bjt=started.isoformat(), http_status=None, usage=None, status="failed",
                      fee_cny=None, fee_period=None, cache_split_verified=None, json_object=False)
        try:
            with opener.open(req, timeout=timeout) as response:
                record["http_status"] = response.getcode()
                raw = response.read(MAX_BODY)
            self.measure(record, raw, started)
            return BufferedReply(raw, record["http_status"])
        except error.HTTPError as exc:
            record.update(http_status=exc.code, failure="HTTPError")
            if exc.code in (401, 402, 403):
                self.halt = f"provider_http_{exc.code}"
            raise
        except (error.URLError, TimeoutError, OSError) as exc:
            record["failure"] = type(exc).__name__
            reason = getattr(exc, "reason", None)
            if isinstance(reason, BaseException):
                record["transport_reason"] = type(reason).__name__
            raise
        finally:
            record["duration_ms"] = round((perf_counter_ns() - begin) / 1e6, 3)
            self.calls.append(record)
            append_json(self.out / "calls.jsonl", record)

    def measure(self, record, raw, started):
        try:
            payload = json.loads(raw)
            upstream_usage = payload.get("usage")
            usage = {k: v for k, v in upstream_usage.items() if type(v) is int and v >= 0} \
                if isinstance(upstream_usage, dict) else {}
            record.update(provider_model=payload.get("model"), provider_request_id=payload.get("id"),
                          usage=usage or None)
            record["fee_cny"], record["fee_period"], record["cache_split_verified"] = price(usage, started)
            if usage.get("prompt_tokens", 0) > MAX_INPUT or usage.get("completion_tokens", 0) > MAX_OUTPUT:
                self.halt = "supplier_token_bound"
            choice = payload["choices"][0]
            record["finish_reason"] = choice.get("finish_reason")
            output = json.loads(choice["message"]["content"])
            if not isinstance(output, dict):
                raise ValueError("response is not an object")
            record.update(status="json_received", json_object=True)
            if self.variant.startswith("rag:"):
                record["model_abstained"] = output.get("abstained") if type(output.get("abstained")) is bool else None
                citations = output.get("citations")
                record["model_citations"] = citations if isinstance(citations, list) and all(
                    isinstance(c, str) for c in citations) else None
        except (ValueError, TypeError, AttributeError, KeyError, IndexError):
            record["failure"] = "provider_output_invalid"

    def annotate(self, row, case, calls):
        row["request"] = {"text": case["input"].get("text")} if case["experiment"] == "intent" else {
            "question": case["input"]["question"]}
        row["expected"] = case["expected"]
        row["provider_attempts"] = [call["attempt"] for call in calls]
        if row["mode"] == "live" and not calls:
            if row["status"] == "measured":
                row.update(mode="local", execution="local_retrieval_gate")
                if row["experiment"] != "rag" or row["result"].get("abstained") is not True:
                    raise ValueError("A model treatment unexpectedly made no request")
            elif self.halt:
                row.update(status="blocked", reason=self.halt)
                row.pop("elapsed_ms", None)
        elif calls:
            row["execution"] = "real_provider"
            if row["status"] == "measured" and any(call["status"] != "json_received" for call in calls):
                # Keep the product fallback and its raw legacy score, but exclude
                # transport/format errors from successes attributed to the model.
                row["fallback_scores"] = row.pop("scores")
                row.update(status="error", error_type="ProviderRequestFailed", execution="provider_failure_fallback")
            if row["experiment"] == "rag" and row["status"] == "measured":
                returned = row["result"].get("abstained")
                if all(call["model_abstained"] is not True for call in calls) and returned is True:
                    row["execution"] = "real_provider_guarded_abstention"


FROZEN_PATHS = (
    "agents", "experiments/cases", "knowledge", "services/api",
    "reports/experiments/run.py", "reports/experiments/scoring.py",
)


def resume_state(cases, params, out, expected_pending):
    original = read_json(out / "manifest.json")
    prior_resume = read_json(out / "resume.json")
    fixed = {"mode": "live", "model": MODEL, "thinking": "disabled", "repeat": 1, "retries": 0,
             "temperature": "provider default", "timeout_s": DEADLINE,
             "max_input_tokens": MAX_INPUT, "max_output_tokens": MAX_OUTPUT,
             "request_limit": MODEL_LIMIT, "authorized_cny": str(BUDGET),
             "reserve_per_request_cny": str(RESERVE), "input_sha256": params["input_sha256"],
             "corpus_sha256": params["corpus_sha256"], "rag_schedule": params["rag_schedule"],
             "scorer_sha256": sha(Path(__file__).with_name("scoring.py").read_bytes())}
    base = original.get("git_base")
    if ((out / "summary.json").exists() or not isinstance(base, str) or len(base) != 40
            or any(c not in "0123456789abcdef" for c in base)
            or prior_resume.get("git_base") != base
            or any(record.get(key) != value for record in (original, prior_resume)
                   for key, value in fixed.items())):
        raise ValueError("Resume requires the original incomplete run and unchanged frozen settings")
    for command in (["git", "merge-base", "--is-ancestor", base, "HEAD"],
                    ["git", "diff", "--quiet", base, "--", *FROZEN_PATHS]):
        if subprocess.run(command, cwd=ROOT, stderr=subprocess.DEVNULL, timeout=8).returncode:
            raise ValueError("The checkout differs from the frozen experiment code or data")

    reservations = read_jsonl(out / "reservations.jsonl")
    calls = read_jsonl(out / "calls.jsonl")
    rows = read_jsonl(out / "observations.jsonl")
    attempted = {(r["case_id"], r["variant"]) for r in reservations}
    intent = {c["id"] for c in cases if c["experiment"] == "intent"}
    observed = {(r["case_id"], r["variant"]) for r in rows}
    rag_variants = [(s["case_id"], "rag:" + v) for s in params["rag_schedule"]
                    for v in VARIANTS["rag"] if s[v]]
    scheduled = {(case_id, "intent:llm") for case_id in intent} | set(rag_variants)
    pending = [key for key in rag_variants if key not in attempted]
    reserved = sum((Decimal(r["reserved_cny"]) for r in reservations), Decimal(0))
    if (len(observed) != len(rows) or len(attempted) != len(reservations)
            or attempted - scheduled
            or any((cid, v) not in observed for cid in intent for v in VARIANTS["intent"])
            or any((cid, "intent:llm") not in attempted for cid in intent)
            or any((cid, v.split(":", 1)[1]) in observed and (cid, v) not in attempted
                   for cid, v in scheduled)
            or [r["attempt"] for r in reservations] != list(range(1, len(reservations) + 1))
            or any(r["model"] != MODEL or Decimal(r["reserved_cny"]) != RESERVE for r in reservations)):
        raise ValueError("Reservation and observation ledgers do not match the completed intent and RAG plan")
    attempts = {entry["attempt"]: entry for entry in reservations}
    if (len({call["attempt"] for call in calls}) != len(calls)
            or any(call["attempt"] not in attempts or any(
                call[key] != attempts[call["attempt"]][key] for key in ("case_id", "variant", "model", "reserved_cny")
            ) for call in calls)
            or any(c.get("http_status") in (401, 402, 403) for c in calls)):
        raise ValueError("Call receipts do not match the ledger or show an account failure")
    planned_reserve = reserved + RESERVE * len(pending)
    if len(reservations) + len(pending) > MODEL_LIMIT or planned_reserve > BUDGET:
        raise ValueError("Continuation would exceed a batch limit")
    if expected_pending is not None and len(pending) != expected_pending:
        raise ValueError(f"Expected {expected_pending} pending requests, found {len(pending)}")
    return {"original": original, "reservations": reservations, "calls": calls, "rows": rows,
            "pending": pending, "reserved_cny": str(reserved), "planned_reserve_cny": str(planned_reserve)}


@contextmanager
def resume_lock(out):
    # Hold the operating-system lock for the life of the run, including balance
    # checks. Closing the handle releases it after an interruption.
    with (out / ".resume.lock").open("a+b") as file:
        file.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def rag_metrics(rows):
    treatments = {(row["case_id"], row["variant"]): row for row in rows if row["experiment"] == "rag"}
    variants = VARIANTS["rag"]
    question_ids = sorted({case_id for case_id, _ in treatments})
    matched = [case_id for case_id in question_ids if all(
        (row := treatments.get((case_id, variant), {})).get("status") == "measured"
        and row.get("provider_attempts") for variant in variants
    )]

    def counts(entries):
        measured = [row for row in entries if row["status"] == "measured"]
        attempted = [row for row in entries if row["status"] != "blocked"]
        refusal_cases = [row for row in attempted if row["expected"]["abstained"]]
        return {
            "scheduled": len(entries),
            "blocked": len(entries) - len(attempted),
            "errors": len(attempted) - len(measured),
            "whole": [sum(row["scores"]["passed"] for row in measured), len(attempted)],
            "facts": [sum(row["scores"]["fact_hits"] for row in measured),
                      sum(len(row["expected"]["facts"]) for row in attempted)],
            "citation_precision": [sum(row["scores"]["citation_hits"] for row in measured),
                                   sum(row["scores"]["citation_total"] for row in measured)],
            "citation_recall": [sum(row["scores"]["citation_hits"] for row in measured),
                                sum(len(row["expected"]["sources"]) for row in attempted)],
            "refusal": [sum(row["status"] == "measured" and row["result"]["abstained"] for row in refusal_cases),
                        len(refusal_cases)],
            "local_retrieval_gates": sum(row.get("execution") == "local_retrieval_gate" for row in measured),
        }

    return {"valid_model_pairs": len(matched), "valid_model_pair_ids": matched,
            "all_treatments": {variant: counts([row for (_, v), row in treatments.items() if v == variant])
                               for variant in variants},
            "paired_model_only": {variant: counts([treatments[case_id, variant] for case_id in matched])
                                  for variant in variants}}


def execute(cases, params, out, env, before, continuation=None):
    initial = {"git_base": revision(), "timestamp_bjt": datetime.now(CHINA).isoformat(), "mode": "live",
               "model": MODEL, "thinking": "disabled", "repeat": 1, "retries": 0,
               "temperature": "provider default", "timeout_s": DEADLINE, "max_input_tokens": MAX_INPUT,
               "max_output_tokens": MAX_OUTPUT, "request_limit": MODEL_LIMIT, "authorized_cny": str(BUDGET),
               "reserve_per_request_cny": str(RESERVE), "balance_before": before,
               "pricing_url": "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/",
               "runner_sha256": sha(Path(__file__).read_bytes()),
               "scorer_sha256": sha(Path(__file__).with_name("scoring.py").read_bytes()), **params}
    ledger = Ledger(out)
    if continuation is not None:
        initial["checkout_sha"] = initial["git_base"]
        initial["git_base"] = continuation["original"]["git_base"]
        reservations = continuation["reservations"]
        ledger.calls = continuation["calls"]
        rows = continuation["rows"]
        ledger.reservations = len(reservations)
        initial["already_reserved"] = ledger.reservations
        initial["pending_requests"] = continuation["pending"]
        initial["network_allowlist"] = ["GET DeepSeek /user/balance", "POST DeepSeek /chat/completions"]
        stamp = datetime.now(CHINA).strftime("%Y%m%dT%H%M%S%f")
        journal = out / f"resume-{stamp}-after-{ledger.reservations:02d}.json"
        with journal.open("x", encoding="utf-8", newline="\n") as file:
            file.write(encode(initial) + "\n")
    else:
        reservations, rows = [], []
        out.mkdir(parents=True, exist_ok=False)
        (out / "manifest.json").write_text(encode(initial) + "\n", encoding="utf-8", newline="\n")

    adapters = {"intent:rules": experiments.intent_rules, "intent:llm": experiments.intent_llm,
                "rag:without_rag": experiments.rag_without, "rag:with_rag": experiments.rag_with}
    modes = {name: "local" if name == "intent:rules" else "live" for name in adapters}
    proxy = SimpleNamespace(Request=request.Request, build_opener=ledger.wrap)
    observed = {(row["case_id"], row["variant"]) for row in rows}
    prior = {(entry["case_id"], entry["variant"]): entry for entry in reservations}
    by_attempt = {call["attempt"]: call for call in ledger.calls}

    def write_observation(row):
        rows.append(row)
        append_json(out / "observations.jsonl", row)
        print(row["case_id"], row["variant"], row["status"], row.get("scores", {}).get("passed"),
              len(row["provider_attempts"]), flush=True)

    with patch.object(model, "request", proxy), patch.object(
            experiments, "_client", lambda: model.ModelClient(env=env, timeout=DEADLINE)):
        for case in cases:
            ledger.case = case["id"]
            experiment = case["experiment"]
            named = {}
            for variant in VARIANTS[experiment]:
                key = f"{experiment}:{variant}"
                if (case["id"], variant) in observed:
                    continue
                already = prior.get((case["id"], key))
                if continuation is not None and experiment != "rag":
                    raise ValueError("Intent rows must not be rerun during a RAG continuation")
                if already:
                    receipt = by_attempt.get(already["attempt"])
                    row = {"case_id": case["id"], "experiment": experiment, "variant": variant,
                           "repeat": 1, "mode": "live", "status": "error",
                           "error_type": "InterruptedProviderAttempt"}
                    if receipt is not None:
                        row.update(elapsed_ms=receipt["duration_ms"],
                                   error_type=receipt.get("failure") or "InterruptedBeforeScoring")
                    else:
                        row.update(elapsed_ms=0, latency_measured=False)
                    ledger.annotate(row, case, [receipt or already])
                    write_observation(row)
                    continue
                def run(data, name=key, fn=adapters[key]):
                    ledger.variant = name
                    return fn(data)
                named[key] = run
            cursor = len(ledger.calls)
            for row in run_cases({"cases": [case]}, named, modes, 1):
                if f"{experiment}:{row['variant']}" not in named:
                    continue
                calls = ledger.calls[cursor:]
                cursor = len(ledger.calls)
                ledger.annotate(row, case, calls)
                write_observation(row)
    try:
        after = balance(env["MODEL_API_KEY"])
    except (error.URLError, TimeoutError, OSError, ValueError, KeyError, StopIteration) as exc:
        after = {"error_type": type(exc).__name__}
    result = summarize(rows)
    for row in rows:
        if row.get("latency_measured") is False:
            arm = result["variants"][f"{row['experiment']}:{row['variant']}"]
            arm.update(p50_ms=None, p95_ms=None)
    result["rag_metrics"] = rag_metrics(rows)
    result["run"] = {"requests": ledger.reservations, "http_200": sum(c["http_status"] == 200 for c in ledger.calls),
                     "decoded_objects": sum(c["json_object"] for c in ledger.calls), "halt": ledger.halt,
                     "statuses": dict(Counter(r["status"] for r in rows)), "balance_after": after,
                     "input_tokens_known": sum((c["usage"] or {}).get("prompt_tokens", 0) for c in ledger.calls),
                     "output_tokens_known": sum((c["usage"] or {}).get("completion_tokens", 0) for c in ledger.calls),
                     "priced_requests": sum(c["fee_cny"] is not None for c in ledger.calls),
                     "fees_known_cny": str(sum(Decimal(c["fee_cny"]) for c in ledger.calls if c["fee_cny"] is not None)),
                     "reservation_cny": str(ledger.reservations * RESERVE),
                     "execution_modes": dict(Counter(r.get("execution", r["mode"]) for r in rows))}
    (out / "summary.json").write_text(encode(result) + "\n", encoding="utf-8", newline="\n")
    print(encode(result["run"]), flush=True)
    return int(any(r["status"] != "measured" or not r["scores"]["passed"] for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Send the authorized, metered real requests")
    parser.add_argument("--resume", action="store_true", help="Continue only previously unattempted treatments")
    parser.add_argument("--expected-pending", type=int, help="Expected unsent model requests in the current batch")
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    cases, params = load_selected()
    if args.resume and (not args.out or not args.out.is_dir()):
        parser.error("--resume requires the existing experiment directory")
    if args.expected_pending is not None and not args.resume:
        parser.error("--expected-pending requires --resume")
    if not args.execute:
        if args.resume:
            state = resume_state(cases, params, args.out, args.expected_pending)
            print(encode({"preserved_attempts": len(state["reservations"]), "new_requests": len(state["pending"]),
                          "pending": state["pending"], "already_reserved_cny": state["reserved_cny"],
                          "planned_reserve_cny": state["planned_reserve_cny"], "new_intent_requests": 0}))
        else:
            print(encode(params))
        return 0
    if not args.env_file or not args.out or args.out.exists() != args.resume:
        parser.error("--execute requires --env-file and a new --out, or an existing --out with --resume")
    with resume_lock(args.out) if args.resume else nullcontext():
        state = resume_state(cases, params, args.out, args.expected_pending) if args.resume else None
        env = local_configuration(args.env_file)
        sys.addaudithook(allow_official_requests)
        before = balance(env["MODEL_API_KEY"])
        if not before["available"] or Decimal(before["cny"]) - BUDGET < BALANCE_FLOOR:
            raise RuntimeError("Insufficient balance for the authorized batch and retained reserve")
        print("BATCH_START", encode({"balance_before": before,
              "already_reserved": len(state["reservations"]) if state else 0,
              "max_new_requests": len(state["pending"]) if state else MODEL_LIMIT,
              "reservation_cny": state["planned_reserve_cny"] if state else str(RESERVE * MODEL_LIMIT)}), flush=True)
        return execute(cases, params, args.out, env, before, state)


if __name__ == "__main__":
    raise SystemExit(main())
