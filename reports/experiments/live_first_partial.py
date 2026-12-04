"""Summarize a stopped first-batch experiment without contacting a provider."""
import argparse
from collections import Counter
from decimal import Decimal
from pathlib import Path
from time import perf_counter_ns

from agents import model, rag
from services.api import knowledge

from .live_first import read_jsonl, load_selected
from .run import VARIANTS, encode, public_result, read_json, summarize
from .scoring import score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new destination to retain historical reports")
    plan, params = load_selected()
    manifest = read_json(args.raw / "manifest.json")
    if manifest["input_sha256"] != params["input_sha256"] or manifest["corpus_sha256"] != params["corpus_sha256"]:
        raise ValueError("The stopped run references a different frozen dataset")

    rows = read_jsonl(args.raw / "observations.jsonl")
    observed = {(r["case_id"], r["variant"]) for r in rows}
    reservations = read_jsonl(args.raw / "reservations.jsonl")
    paid_attempts = {(r["case_id"], r["variant"]): r["attempt"] for r in reservations}
    if len(paid_attempts) != len(reservations):
        raise ValueError("Duplicate reservation requires manual audit")
    calls = read_jsonl(args.raw / "calls.jsonl")
    if len(calls) > len(reservations):
        raise ValueError("Call ledger exceeds the reservations")
    corpus = knowledge.load_corpus()

    for case in plan:
        for variant in VARIANTS[case["experiment"]]:
            experiment = case["experiment"]
            cid = case["id"]
            if (cid, variant) in observed:
                continue
            attempted = paid_attempts.get((cid, f"{experiment}:{variant}"))
            row = {"case_id": cid, "experiment": experiment, "variant": variant, "repeat": 1,
                   "mode": "live", "expected": case["expected"], "provider_attempts": [attempted] if attempted else [],
                   "request": {field: case["input"][field] for field in ("question", "text")
                               if field in case["input"]}}
            if attempted:
                row.update(status="error", error_type="InterruptedBeforeObservation", execution="provider_attempt")
            elif experiment == "rag" and variant == "with_rag" and not rag.retrieve(case["input"]["question"], corpus):
                # No document matches. The production RAG adapter takes the
                # same deterministic branch before inspecting model readiness.
                started = perf_counter_ns()
                result, _ = public_result(experiment, rag.answer(
                    case["input"]["question"], corpus=corpus, client=model.ModelClient(env={})))
                row.update(mode="local", execution="local_retrieval_gate", status="measured",
                           scores=score(experiment, case["input"], case["expected"], result), result=result,
                           elapsed_ms=(perf_counter_ns() - started) / 1e6, usage={"calls": 0}, latency_measured=False)
            else:
                row.update(status="blocked", reason="executor_external_telemetry_rejected")
            rows.append(row)

    # The offline postprocessing check is not a product latency observation.
    result = summarize(rows)
    if any(r.get("latency_measured") is False for r in rows):
        result["variants"]["rag:with_rag"].update(p50_ms=None, p95_ms=None)
    known_fees = sum((Decimal(c["fee_cny"]) for c in calls if c["fee_cny"] is not None), Decimal(0))
    reserved = sum((Decimal(r["reserved_cny"]) for r in reservations), Decimal(0))
    result["run"] = {"requests": len(reservations), "http_200": sum(c["http_status"] == 200 for c in calls),
                     "decoded_objects": sum(c["json_object"] for c in calls), "halt": "executor_external_telemetry_rejected",
                     "statuses": dict(Counter(r["status"] for r in rows)),
                     "balance_after": {"status": "not_queried_after_executor_stop"},
                     "input_tokens_known": sum((c["usage"] or {}).get("prompt_tokens", 0) for c in calls),
                     "output_tokens_known": sum((c["usage"] or {}).get("completion_tokens", 0) for c in calls),
                     "priced_requests": sum(c["fee_cny"] is not None for c in calls),
                     "fees_known_cny": str(known_fees), "reservation_cny": str(reserved),
                     "execution_modes": dict(Counter(r.get("execution", r["mode"]) for r in rows))}
    args.out.mkdir(parents=True)
    (args.out / "observations.jsonl").write_text("".join(encode(r) + "\n" for r in rows),
                                                encoding="utf-8", newline="\n")
    (args.out / "summary.json").write_text(encode(result) + "\n", encoding="utf-8", newline="\n")
    print(encode(result["run"]))


if __name__ == "__main__":
    main()
