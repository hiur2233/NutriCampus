"""Validate project evidence without executing records or contacting external services."""
import argparse
import datetime as dt
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SENSITIVE = re.compile(r"(?i)(?:\bsk-[a-z0-9_-]{16,}|\bgh[pousr]_[a-z0-9]{16,}|github_pat_[a-z0-9_]{16,}|-----BEGIN [^-]*PRIVATE KEY-----|\b(?:authorization|cookie|set-cookie)\s*:\s*\S+|\b(?:api[_-]?key|access[_-]?token|password|secret)\b[\"']?\s*[:=]\s*[\"']?[a-z0-9_+/.-]{8,}|<think>|\"(?:chain_of_thought|reasoning_content)\"\s*:)")
GITHUB = re.compile(r"https://github\.com/hiur2233/NutriCampus/(?:pull/[1-9]\d*|commit/[a-f0-9]{40})/?")
COUNTS = {"input_tokens", "output_tokens", "total_tokens", "passed", "failed", "skipped", "sample_count", "calls", "count"}

def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("JSON 对象包含重复字段")
        obj[key] = value
    return obj

def task_owners(root):
    result = {}
    for line in (root / "TASKS.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        task = re.match(r"(TASK-\d{3,})\b", cells[0])
        owners = re.match(r"([A-E](?:/[A-E])*)(?:\s|$)", cells[1])
        if task and owners:
            result[task[1]] = owners[1].split("/")
    return result

def supported_reference(ref, root):
    if not isinstance(ref, str) or not ref.strip():
        return False
    if GITHUB.fullmatch(ref):
        return True
    if "\\" in ref or ":" in ref or ref.startswith("/") or ".." in ref.split("/"):
        return False
    p = (root / ref).resolve()
    return p.is_relative_to(root) and p.is_file() and not any(
        x.lower() in {".git", ".env", "raw-private", "private", "secrets"} for x in p.parts
    ) and p.suffix.lower() not in {".key", ".pem", ".pfx"}

def check(event, path, root, schema, owners):
    if not isinstance(event, dict) or set(event) != set(schema["required"]):
        raise ValueError("字段缺失或包含 schema 之外的字段")
    for key, rule in schema["properties"].items():
        value = event[key]
        if "enum" in rule:
            if value not in rule["enum"]:
                raise ValueError(f"{key} 枚举无效")
        elif key not in {"evidence", "metrics"}:
            if value is None and "null" in rule["type"]:
                continue
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{key} 应为非空文本")
    if path.parent.name != event["member"] or path.stem != event["task_id"]:
        raise ValueError("成员目录、文件名与任务字段不一致")
    if event["member"] not in owners.get(event["task_id"], ()):
        raise ValueError("成员与 TASKS.md 的任务归属不一致")
    if event["timestamp"] is not None:
        moment = dt.datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
        if moment.tzinfo is None:
            raise ValueError("timestamp 缺少时区")
    refs = event["evidence"]
    if refs is not None and (not isinstance(refs, list) or not all(supported_reference(r, root) for r in refs)):
        raise ValueError("evidence 中有不存在、不安全的路径或无效的项目 PR/Commit 链接")
    if event["status"] in {"verified", "used", "installed", "failed"} and not refs:
        raise ValueError("实际执行状态需要可定位的 evidence")
    metrics = event["metrics"]
    if metrics is not None and not isinstance(metrics, dict):
        raise ValueError("metrics 应为对象或 null")
    metrics = metrics or {}
    for key, value in metrics.items():
        if value is None:
            continue
        if key in COUNTS and (type(value) is not int or value < 0):
            raise ValueError(f"metrics.{key} 应为非负整数")
        if key in {"cost", "duration_ms"} and (type(value) not in (float, int) or not math.isfinite(value) or value < 0):
            raise ValueError(f"metrics.{key} 应为非负有限数值")
    if metrics.get("cost") is not None and not re.fullmatch(r"[A-Z]{3}", str(metrics.get("currency"))):
        raise ValueError("费用需注明三位大写币种代码")
    if event["category"] in {"model_call", "test", "experiment"} and event["status"] in {"used","failed","verified"}:
        if not isinstance(metrics.get("run_id"), str) or not metrics["run_id"].strip():
            raise ValueError("调用、测试和实验需 metrics.run_id")
    if re.search(r"(?:^|[-_])(?:example|fixture)(?:[-_]|$)", event["event_id"], re.I):
        raise ValueError("格式示例及测试夹具应放在 tests/，不进入正式事件目录")
    if SENSITIVE.search(json.dumps(event,ensure_ascii=False)):
        raise ValueError("疑似敏感凭据、请求头或隐藏推理，具体内容已省略")

def load_events(root=ROOT, deduplicate=False):
    root = Path(root).resolve()
    folder = root / "docs/evidence"
    schema = json.loads((folder / "schema.json").read_text(encoding="utf-8"))
    owners = task_owners(root)
    events, runs, errors = {}, {}, []
    for path in sorted(folder.rglob("*.jsonl")):
        relative = path.relative_to(root)
        if path.parent.parent != folder or path.parent.name not in set("ABCDE") or not path.resolve().is_relative_to(folder):
            errors.append(f"{relative}: 只能读取成员目录中的任务文件")
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeError:
            errors.append(f"{relative}: 无效 UTF-8")
            continue
        for i, line in enumerate(lines, 1):
            try:
                event = json.loads(line, object_pairs_hook=unique_fields, parse_constant=lambda _: _invalid_constant())
                check(event, path, root, schema, owners)
                eid = event["event_id"]
                if eid in events:
                    if deduplicate and event == events[eid]:
                        continue
                    raise ValueError("重复 event_id")
                rid = (event["metrics"] or {}).get("run_id")
                if rid and event["category"] in {"model_call","test","experiment"}:
                    key = (event["category"], event["mode"], rid)
                    if key in runs:
                        raise ValueError("重复运行编号，请合并同一执行的证据")
                    runs[key] = eid
                events[eid] = event
            except (ValueError,TypeError) as exc:
                errors.append(f"{relative}:{i}: {exc}")
    if errors:
        raise ValueError("\n".join(errors))
    return list(events.values())

def _invalid_constant():
    raise ValueError("JSON 不支持 NaN/Infinity")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        records = load_events(args.root)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"验证通过：{len(records)} 条事件")
