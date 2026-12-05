"""Generate course evidence reports. Run from any working directory."""
import argparse
import csv
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from validate_evidence import load_events

ROOT = Path(__file__).resolve().parents[1]
SUCCESS = {"used", "verified"}
MOCK = {"mock", "demo", "simulated"}
CATEGORIES = "model skill dev_agent product_agent prompt tool framework tool_function knowledge algorithm code bugfix data model_call test experiment human visual".split()


def day(timestamp):
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=8))).date()


def filter_events(events, member=None, task=None, category=None, since=None, until=None):
    return [e for e in events if (not member or e["member"] == member)
            and (not task or e["task_id"] == task) and (not category or e["category"] == category)
            and (not since or e["timestamp"] and day(e["timestamp"]) >= since) and (not until or e["timestamp"] and day(e["timestamp"]) <= until)]


def md(value):
    return str(value or "未知").replace("|", "／").replace("\n", " ").replace("<", "&lt;")


def csv_value(value):
    if isinstance(value, (list, dict)):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def table(path, header, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(header)
        for row in rows or [["暂无证据"] + [None] * (len(header)-1)]:
            writer.writerow([csv_value(x) for x in row])


def snapshot(root):
    path = root / "docs/evidence/git-snapshot.json"
    return json.loads(path.read_text(encoding="utf-8"))["commits"] if path.is_file() else None


def git_history(root):
    """Read committed history only when the evidence belongs to this repository."""
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.DEVNULL,
                                       timeout=20).decode("utf-8", errors="replace").strip()
    try:
        if Path(git("rev-parse", "--show-toplevel")).resolve() != root.resolve():
            return snapshot(root)
        raw = git("log", "--format=%H%x09%aI%x09%s")
        return [line.split("\t", 2) for line in raw.splitlines() if line]
    except (OSError, subprocess.SubprocessError):
        return snapshot(root)


def model_request(event):
    """Count provider submissions, preserving aggregate run and auth distinctions."""
    if event.get("mode") != "live" or event["status"] not in SUCCESS | {"failed"}:
        return "not_live", 0
    metrics = event.get("metrics") or {}
    kind = metrics.get("request_kind")
    if kind in {"authentication", "balance", "model_list"} or metrics.get("generation_calls") == 0:
        return kind or "non_generation", 1
    # Before request_kind was recorded, B labelled its GET probe explicitly.
    if event["name"].casefold().endswith("/ authentication"):
        return "authentication", 1
    count = metrics.get("calls", 1)
    return "generation", count if type(count) is int and count >= 0 else 1


def request_failures(event, count):
    metrics = event.get("metrics") or {}
    accepted = metrics.get("http_200")
    if type(accepted) is int and 0 <= accepted <= count:
        return count - accepted
    return count if event["status"] == "failed" else 0


def render(root, out, **filters):
    events = sorted(filter_events(load_events(root, deduplicate=True), **filters),
                    key=lambda e: (e["timestamp"] or "", e["event_id"]))
    out.mkdir(parents=True, exist_ok=True)
    def write(name, lines):
        (out / (name + ".md")).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def group(categories):
        return [e for e in events if e["category"] in categories]

    def narrative(e):
        return (f"- {md(e['event_id'])} · {md(e['category'])} · {md(e['name'])} "
                f"（{md(e.get('version'))}，{md(e['status'])}/{md(e.get('mode'))}）"
                f" {md(e['description'])} → {md(e.get('outcome'))}。"
                f" 限制：{md(e.get('limitations'))}。证据：{md('、'.join(e.get('evidence') or []))}")

    for title, cats in [("PROMPTS_SUMMARY", {"prompt"}), ("TECHNIQUES_SUMMARY", {"framework","algorithm","tool","tool_function"}),
                        ("EVIDENCE_INDEX", set(e["category"] for e in events))]:
        write(title, ["# " + title, ""] + ([narrative(e) for e in group(cats)] or ["暂无证据"]))

    for filename, cats in [("SKILLS", {"skill"}), ("MODELS", {"model","model_call"}),
                           ("AGENTS", {"product_agent","dev_agent"})]:
        grouped = defaultdict(list)
        for e in group(cats):
            key = tuple(e.get(k) for k in ("category","name","platform","model","source","version",
                                           "environment","mode","status"))
            grouped[key].append(e)
        rows = []
        for k, es in grouped.items():
            actual = k[-1] in SUCCESS and k[-2] not in MOCK
            rows.append([*k, len(es), len(es) if actual else 0, " ".join(e["event_id"] for e in es),
                         " | ".join(e["outcome"] for e in es if e.get("outcome"))])
        table(out / (filename+"_SUMMARY.csv"), ["类别","名称","平台","模型","来源","版本","环境","方式","状态",
                                               "事件数","实际使用事件数","事件编号","成果"], rows)

    for filename, category, fields in [
        ("TESTS","test",["run_id","passed","failed","skipped","duration_ms"]),
        ("EXPERIMENTS","experiment",["run_id","sample_count","dataset_version","baseline","method"]),
        ("MODEL_USAGE","model_call",["run_id","input_tokens","output_tokens","duration_ms","cost","currency"])]:
        rows = []
        for e in group({category}):
            metrics = e.get("metrics") or {}
            request = model_request(e) if category == "model_call" else ()
            rows.append([e["event_id"], e["member"], e["task_id"], e["name"], e.get("platform"), e.get("model"),
                         e.get("mode"), e["status"], e.get("environment"), *request, *[metrics.get(k) for k in fields], metrics,
                         e.get("outcome"), e.get("evidence")])
        request_columns = ["request_kind", "requests"] if category == "model_call" else []
        table(out / (filename+"_SUMMARY.csv" if filename != "EXPERIMENTS" else "EXPERIMENTS_SUMMARY.csv"),
              ["事件","组","任务","名称","平台","模型","方式","状态","环境",*request_columns,*fields,"原始指标","成果","证据"],rows)

    history = git_history(root)
    observed = {e["task_id"] for e in events}
    if history is not None:
        selected = []
        for sha, stamp, subject in history:
            tasks = set(re.findall(r"\bTASK-\d+\b", subject))
            if filters.get("task") and filters["task"] not in tasks:
                continue
            if (filters.get("member") or filters.get("category")) and not tasks & observed:
                continue
            if filters.get("since") and day(stamp) < filters["since"] or filters.get("until") and day(stamp)>filters["until"]:
                continue
            selected.append([sha,stamp,subject])
        history = selected
    rows = []
    for m in sorted({e["member"] for e in events}):
        es = [e for e in events if e["member"] == m]
        refs = sorted({ref for e in es for ref in e.get("evidence") or [] if "/pull/" in ref or "/commit/" in ref})
        rows.append([m,len(es),sorted({e["task_id"] for e in es}),refs,[e["event_id"] for e in es]])
    table(out/"CONTRIBUTIONS_SUMMARY.csv",["成员","证据事件数","涉及任务","提交及PR引用","事件编号"],rows)
    classified = [(e, *model_request(e)) for e in group({"model_call"})]
    calls = [e for e, kind, _ in classified if kind == "generation"]
    generation_count = sum(n for _, kind, n in classified if kind == "generation")
    failed_count = sum(request_failures(e, n) for e, kind, n in classified if kind == "generation")
    auth_count = sum(n for _, kind, n in classified if kind not in {"generation", "not_live"})
    totals = []
    for key in ("input_tokens","output_tokens","duration_ms"):
        vals = [(e.get("metrics") or {}).get(key) for e in calls]
        known = [v for v in vals if type(v) in (int,float)]
        totals.append(f"- {key}：{sum(known) if known else '暂无证据'}（{len(known)}/{len(calls)} 条生成证据有记录，含聚合）")
    currency = defaultdict(list)
    for e in calls:
        m = e.get("metrics") or {}
        if m.get("currency") and type(m.get("cost")) in (int,float):
            currency[m["currency"]].append(m["cost"])
    totals += [f"- {k} 已知费用：{sum(v):.8g}（{len(v)}/{len(calls)} 条生成证据有该币种金额）" for k,v in currency.items()] or ["- 费用：暂无证据"]
    counts = Counter(e["category"] for e in events)
    write("AI_DEVELOPMENT_SUMMARY",["# AI 开发统计","",f"筛选条件：{filters}。共 {len(events)} 条唯一事件。",
          "",*(f"- {k}：{counts[k] if counts[k] else '暂无证据'}" for k in sorted(set(CATEGORIES)|set(counts))),
          "",f"真实生成请求 {generation_count} 次，其中记录失败或未有 HTTP 200 回执 {failed_count} 次。",
          f"模型调用类证据另记录非生成请求 {auth_count} 次。业务状态与 HTTP 回执分开。",
          *totals,"","## Git 提交（按提交标题中的任务关联，不能推断个人作者或 AI 生成比例）","",
          *([f"- {sha[:12]} · {stamp} · {md(subject)}" for sha,stamp,subject in history] if history else
            ["未获得当前仓库 Git 历史" if history is None else "暂无证据"])])
    slides = ["# 汇报素材","", "仅选有证据支持的实际执行结果。"]
    for k in sorted(set(CATEGORIES)|set(counts)):
        es = [e for e in group({k}) if e.get("evidence") and e.get("outcome") and e["status"] in SUCCESS and e.get("mode") not in MOCK]
        slides += ["",f"## {k}","",*([narrative(e) for e in es] or ["暂无证据"])]
    write("PRESENTATION_MATERIALS",slides)
    return len(events)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--out", type=Path)
    for k in ("member","task","category"):
        p.add_argument("--"+k)
    p.add_argument("--since", type=date.fromisoformat)
    p.add_argument("--until", type=date.fromisoformat)
    a = p.parse_args()
    if a.since and a.until and a.since>a.until:
        p.error("since cannot be after until")
    out = a.out or a.root/"reports/generated"
    try:
        n=render(a.root,out,**{k:getattr(a,k) for k in ("member","task","category","since","until")})
    except (ValueError,OSError) as exc:
        print(str(exc),file=sys.stderr)
        return 1
    print(f"{n} events; 12 reports in {out}")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
