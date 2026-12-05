"""Archive and chart the completed TASK-006 intent and RAG batch offline."""
import argparse
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

from .live_first import BUDGET, MODEL, MODEL_LIMIT, RESERVE, load_selected, price, rag_metrics, read_jsonl
from .run import encode, read_json, summarize

RAW_FILES = ("manifest.json", "resume.json", "reservations.jsonl", "calls.jsonl", "observations.jsonl")
LEDGERS = RAW_FILES[2:]


def verify(raw, stage):
    for filename in RAW_FILES:
        old = (stage / filename).read_bytes()
        new = (raw / filename).read_bytes()
        if (filename in LEDGERS and not new.startswith(old)) or (filename not in LEDGERS and new != old):
            raise ValueError(f"Initial record changed: {filename}")
    cases, params = load_selected()
    manifest = read_json(raw / "manifest.json")
    if any(manifest[k] != params[k] for k in ("input_sha256", "corpus_sha256", "rag_schedule")):
        raise ValueError("Frozen experiment inputs changed")

    reservations, calls, rows = [read_jsonl(raw / name) for name in LEDGERS]
    frozen_calls = {(case["id"], "intent:llm") for case in cases if case["experiment"] == "intent"}
    frozen_calls.update((item["case_id"], "rag:" + arm) for item in params["rag_schedule"]
                        for arm in ("with_rag", "without_rag") if item[arm])
    if (len(reservations) != MODEL_LIMIT or {(r["case_id"], r["variant"]) for r in reservations} != frozen_calls
            or [r["attempt"] for r in reservations] != list(range(1, MODEL_LIMIT + 1))
            or len(calls) != len(reservations)):
        raise ValueError("The request set is incomplete or repeated")
    for reservation, call in zip(reservations, calls):
        if any(call[key] != reservation[key] for key in ("attempt", "case_id", "variant", "model", "reserved_cny")):
            raise ValueError("Receipt does not match its reservation")
        if call["model"] != MODEL or Decimal(call["reserved_cny"]) != RESERVE:
            raise ValueError("Request differs from the authorized model or reserve")
        if call["http_status"] == 200 and call.get("provider_model") != MODEL:
            raise ValueError("The responding model is unexpected")
        if call["fee_cny"] is not None and Decimal(call["fee_cny"]) != Decimal(
                price(call["usage"], datetime.fromisoformat(call["started_bjt"]))[0]):
            raise ValueError("Recorded fee differs from the token receipt")
    if sorted(attempt for row in rows for attempt in row["provider_attempts"]) != list(range(1, MODEL_LIMIT + 1)):
        raise ValueError("Each model attempt must belong to one observation")

    summary = read_json(raw / "summary.json")
    if summary["rag_metrics"] != rag_metrics(rows) or summary["variants"] != summarize(rows)["variants"]:
        raise ValueError("Recorded metrics disagree with the observations")
    fees_known = sum((Decimal(c["fee_cny"]) for c in calls if c["fee_cny"] is not None), Decimal(0))
    unknown = sum(c["fee_cny"] is None for c in calls)
    reserve = sum(Decimal(r["reserved_cny"]) for r in reservations)
    recorded = summary["run"]
    input_tokens = sum((c["usage"] or {}).get("prompt_tokens", 0) for c in calls)
    output_tokens = sum((c["usage"] or {}).get("completion_tokens", 0) for c in calls)
    if (reserve > BUDGET or reserve != Decimal(recorded["reservation_cny"])
            or fees_known != Decimal(recorded["fees_known_cny"]) or recorded["requests"] != len(calls)
            or input_tokens != recorded["input_tokens_known"] or output_tokens != recorded["output_tokens_known"]):
        raise ValueError("Summary does not reconcile with call receipts and budget")

    first_count = len(read_jsonl(stage / "reservations.jsonl"))
    journal, = raw.glob(f"resume-*-after-{first_count:02d}.json")
    continued = read_json(journal)
    if continued["pending_requests"] != [[r["case_id"], r["variant"]] for r in reservations[first_count:]]:
        raise ValueError("Continuation differs from its preflight plan")
    audit = {"first_attempts": first_count, "continuation_attempts": len(calls) - first_count,
             "billed_input_tokens": input_tokens, "billed_output_tokens": output_tokens,
             "unknown_fee_requests": unknown, "known_fee_cny": str(fees_known),
             "fee_bound_cny": str(fees_known + unknown * RESERVE), "reserved_cny": str(reserve),
             "continuation_checkout": continued["checkout_sha"]}
    return summary, journal, audit


def rag_chart(summary, directory):
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams["svg.fonttype"] = "none"
    matplotlib.rcParams["svg.hashsalt"] = "nutricampus-task006-rag-completion"
    import matplotlib.pyplot as plt

    metrics = ("whole", "facts", "citation_precision", "citation_recall", "refusal")
    labels = ("Whole case", "Fact groups", "Citation precision", "Citation recall", "Required refusal")
    comparison = summary["rag_metrics"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.7), layout="constrained", sharey=True)
    for axis, key, title in zip(axes, ("paired_model_only", "all_treatments"),
                                ("Six valid model pairs", "All eight cases per arm")):
        for arm, label, color, shift in (("without_rag", "Without RAG", "#3e6077", -0.19),
                                         ("with_rag", "BM25 RAG", "#007e72", 0.19)):
            for i, field in enumerate(metrics):
                n, d = comparison[key][arm][field]
                x = i + shift
                if d:
                    value = 100 * n / d
                    axis.bar(x, value, 0.34, color=color, label=label if i == 0 else None)
                    axis.annotate(f"{n}/{d}", (x, value), xytext=(0, 4), textcoords="offset points",
                                  ha="center", fontsize=9)
                else:
                    axis.text(x, 3, "N/A", ha="center", fontsize=8, color=color)
        axis.set_xticks(range(len(labels)), labels, rotation=22, ha="right", fontsize=9)
        axis.set_ylim(0, 113)
        axis.set_yticks([0, 25, 50, 75, 100])
        axis.grid(axis="y", alpha=0.22)
        axis.set_axisbelow(True)
        axis.set_title(title, loc="left")
        axis.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Percent")
    axes[0].legend(loc="upper left", frameon=False)
    fig.suptitle("NutriCampus TASK-006 | Frozen knowledge questions", fontsize=15)
    svg = directory / "03-rag-complete.svg"
    fig.savefig(svg, metadata={"Date": None, "Description":
                "The eight-case view includes one BM25 transport failure and one local retrieval refusal."})
    plt.close(fig)
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text(encoding="utf-8").splitlines()) + "\n",
                   encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    summary, journal, audit = verify(args.raw, args.stage)
    args.out.mkdir(parents=True, exist_ok=False)
    originals = [args.raw / name for name in (*LEDGERS, "summary.json")] + [journal]
    for path in originals:
        copyfile(path, args.out / path.name)
    audit["sha256"] = {path.name: sha256(path.read_bytes()).hexdigest() for path in originals}
    (args.out / "audit.json").write_text(encode(audit) + "\n", encoding="utf-8", newline="\n")
    rag_chart(summary, args.out)
    print(encode(audit))


if __name__ == "__main__":
    main()
