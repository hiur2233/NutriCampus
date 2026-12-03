"""Render the measured phase2 results. Matplotlib is a reporting-only dependency."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent
RUNS = [
    ("Mixed / equivalent reduction", "phase2-mixed-20261202"),
    ("Combo-heavy / equivalent reduction", "phase2-combo-20261202"),
    ("Triple-heavy / equivalent reduction", "phase2-triple-20261202"),
    ("Triple-heavy / NO reduction", "phase2-triple-unpruned-20261202"),
]


def main():
    summaries, manifests, observations = {}, {}, {}
    for _, name in RUNS:
        folder = RESULTS / name
        summaries[name] = json.loads((folder / "summary.json").read_text())
        manifests[name] = json.loads((folder / "manifest.json").read_text())
        observations[name] = [json.loads(line) for line in (folder / "observations.jsonl").read_text().splitlines()]

    columns = ["run", "kind", "size", "variant", "attempted", "completed", "completion_rate",
               "feasible", "primary_optimal", "infeasible_proved", "timeouts", "errors",
               "plan_count", "violating_plans", "hard_constraint_violation_rate", "mean_ms",
               "p50_ms", "p95_ms", "max_ms", "mean_model_candidates", "max_model_candidates"]
    with (HERE / "comparison.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for _, name in RUNS:
            for row in sorted(summaries[name]["groups"], key=lambda r: (r["size"], r["variant"])):
                writer.writerow({"run": name, "kind": row["kind"], "size": row["size"], "variant": row["variant"],
                                 "attempted": row["attempted"], "completed": row["completion_passed"],
                                 "completion_rate": row["completion_rate"],
                                 **{key: row[key] for key in ("feasible", "primary_optimal", "infeasible_proved", "timeouts", "errors", "plan_count", "violating_plans", "hard_constraint_violation_rate")},
                                 **{f"{stat}_ms": row["duration_ms"][stat] for stat in ("mean", "p50", "p95", "max")},
                                 "mean_model_candidates": row["candidate_counts"]["model_candidate_count"]["mean"],
                                 "max_model_candidates": row["candidate_counts"]["model_candidate_count"]["max"]})

    with plt.rc_context({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False}):
        fig, axes = plt.subplots(2, 2, figsize=(12, 8.4), constrained_layout=True)
        for ax, (title, name) in zip(axes.flat, RUNS):
            groups = summaries[name]["groups"]
            for variant, color, label in (("enumeration", "#2764a5", "Enumeration"), ("cp_sat", "#c54c37", "CP-SAT")):
                rows = sorted((r for r in groups if r["variant"] == variant), key=lambda r: r["size"])
                sizes = [r["size"] for r in rows]
                for stat, linestyle in (("p50", "-"), ("p95", "--")):
                    ax.plot(sizes, [r["duration_ms"][stat] for r in rows], linestyle=linestyle,
                            color=color, marker="o", markersize=3, label=f"{label} {stat}")
            ax.set_title(title)
            ax.set_yscale("log")
            ax.set_xticks([27, 100, 300, 500, 1000, 1479])
            ax.tick_params(axis="x", labelsize=8, rotation=15)
            ax.set_xlabel("Offerings (27 demo; remaining sizes synthetic)")
            ax.set_ylabel("Full-call latency, milliseconds (log scale)")
            ax.grid(True, alpha=.18, which="both")
            ax.legend(fontsize=8, loc="upper left")
            summary = summaries[name]
            ax.text(.98, .03, f'n={summary["attempted"]}; timeouts={summary["timeouts"]}; '
                    f'violating plans={summary["violating_plans"]}', transform=ax.transAxes,
                    ha="right", va="bottom", fontsize=8,
                    bbox={"facecolor": "white", "alpha": .88, "edgecolor": "#ddd"})
        fig.suptitle("TASK-010 measured paired benchmarks | same seed, constraints and 2 s active budget\n"
                     "All repeats, cold starts and timeouts retained; these are NOT real campus-menu measurements", fontsize=12)
        for extension in ("png", "svg", "pdf"):
            fig.savefig(HERE / f"performance.{extension}", dpi=160)
        svg = HERE / "performance.svg"
        svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
        plt.close(fig)

    combined = {key: sum(s[key] for s in summaries.values())
                for key in ("attempted", "completion_passed", "failed_or_incomplete", "timeouts", "errors", "plan_count", "violating_plans")}
    combined["proved_objective_pairs"] = sum(s["paired"]["both_primary_proved"] for s in summaries.values())
    combined["proved_equal_objectives"] = sum(s["paired"]["proved_equal_objectives"] for s in summaries.values())
    combined["real_menu_experiment_attempts"] = 0
    combined["real_menu_experiment_pass_rate"] = None
    combined["source_sha256"] = {name: hashlib.sha256((RESULTS / name / "summary.json").read_bytes()).hexdigest() for _, name in RUNS}
    (HERE / "combined.json").write_text(json.dumps(combined, ensure_ascii=False, indent=2) + "\n")

    report = ["# TASK-010 第二阶段规模实验与真实数据准入状态", "",
              "源实现提交：`ff0c472`，开发基线 main@`6eda46d`。Linux / Python 3.12 / OR-Tools 9.15.6755；CPU、系统、时钟、源码与数据哈希见每轮 manifest。后续仅修正 TASK-006 CLI 的文档/配置，不改变四轮实测的求解与规模程序；已核对全部实现哈希与当前源码一致。", "",
              "本报告27条为V3演示，100/300/500/1000/1479条为固定种子合成供餐记录。1479只匹配已知OCR候选数量，不是已经去重、可导入或已核验的真实菜单数量。没有真实快照，不报告真实校园性能或真实供餐覆盖。", "",
              "每个菜单8种条件、每种3次重复，两后端交替执行，单线程seed0、相同目标与2秒活动预算。条件含预期无解的低预算，故可行率不等于求解完成率。冷导入计入完整延迟，但单独于活动搜索预算；mean/P50/P95/max均来自全部观测，没有删除不利或冷启动数据。", "",
              "## 四轮完整结果", "",
              "| 菜单结构与配置 | 实际观测 | 完成搜索/证明 | 未完成/超时 | 违规返回方案 | 已证明首选目标一致 |", "|---|---:|---:|---:|---:|---:|"]
    for title, name in RUNS:
        s = summaries[name]
        report.append(f'| {title} | {s["attempted"]} | {s["completion_passed"]} | {s["timeouts"]} | {s["violating_plans"]} | {s["paired"]["proved_equal_objectives"]}/{s["paired"]["both_primary_proved"]} |')
    report += ["", f'合计{combined["attempted"]}条观测、{combined["completion_passed"]}条完成，{combined["timeouts"]}条超时未完成，{combined["violating_plans"]}条返回方案违规；{combined["proved_equal_objectives"]}/{combined["proved_objective_pairs"]}对已证明首选目标一致。超时作为未完成计入分母，CLI对未缩减压力轮返回1；该退出码如实保留，不改写成全通过。', "",
               "未缩减轮77次超时均来自枚举；CP-SAT该轮无超时。未缩减轮126对双方有可行盘，其中91对首选目标相同；67对双方首选已证最优且全部相同。其余59对至少一方首选未证最优，不能列入最优一致率；35对可行目标不同同样保留，不能只筛相同结果。备选未完成但首选已证最优时，独立记录primary_optimal及各plan_optimal。", "",
               "## 1479条合成菜单的完整调用耗时", "",
               "| 配置 | 后端 | n | 均值 ms | P50 ms | P95 ms | 最大 ms | 超时 |", "|---|---|---:|---:|---:|---:|---:|---:|"]
    for title, name in RUNS:
        for row in summaries[name]["groups"]:
            if row["size"] == 1479:
                timing = row["duration_ms"]
                report.append(f'| {title} | {row["variant"]} | {row["attempted"]} | {timing["mean"]:.3f} | {timing["p50"]:.3f} | {timing["p95"]:.3f} | {timing["max"]:.3f} | {row["timeouts"]} |')
    report += ["", "各组n=24，混合不同条件，不能当作单一场景的绝对速度排名。全部规模、每个条件与目标的分组结果在comparison.csv及各轮summary.by_scenario中；小规模也保留枚举更快的观测，不宣称CP-SAT始终占优。", "",
               "## 冷导入、建模及搜索", "",
               "| 轮次首次CP调用 | 依赖导入 ms | 建模 ms | 搜索 ms | 复核 ms | 求解器总耗时 ms |", "|---|---:|---:|---:|---:|---:|"]
    for title, name in RUNS:
        cold = next(row for row in observations[name] if row["variant"] == "cp_sat" and not row["cp_module_imported_before_call"])
        timing = cold["diagnostics"]["timing_ms"]
        report.append(f'| {title} | {timing["import"]:.3f} | {timing["build"]:.3f} | {timing["search"]:.3f} | {timing["verification"]:.3f} | {timing["total"]:.3f} |')
    report += ["", "旧版源码将冷导入计入2秒预算，存在导入耗尽预算后直接降级的机制；新增受控5秒导入测试验证修复。A历史5.03秒观测缺少分段时间，不能断言冷启动是其唯一根因。本轮首次导入、建模、搜索与复核均有实测记录，完整外层耗时另包含调用方输入复制。", "",
               "## 现有框架、联调与真实性边界", "",
               "E的runtime_holdout_v1.json经TASK-006官方入口实跑：21题，63条观测通过，63条缺适配器blocked；其中8条优化与5条HTTP是演示合同夹具，8条RAG待人审。A保留内置枚举槽位，官方运行只挂C的CP适配，不用该不等预处理的延迟发布公平规模排名。未执行真实LLM/RAG，不调用DeepSeek。", "",
               "独立回归覆盖1479合成菜单实际HTTP/SQLite的CP启用、完整套餐类别、未知配料、预算、重复ID与同名不同价、连续换菜、小样逐方案穷举、时限及独立复核。A参考分支测试仅用合成资料及明确标注的容量常量测试覆盖，不是已发布A修复或真实菜单。B对degraded的具体透传仍待B处理。", "",
               "真实数据状态详见 ../phase2-verification-20261202/real-menu-status.json：未收到已授权行级快照，实际可导入完整规模未知，本轮真实菜单实验0次、通过率null。待A提供同版内部快照后用--snapshot及明确的snapshot-kind追加全新运行，不覆盖当前记录。", "",
               "第二阶段Windows尚未实测；第一阶段A的Windows42/42不是本轮新源码验收。公开参考模式供应未知与内部资格映射由A管理，C不把unknown改成真实可售，也不把未知配料改为不含。", "",
               "## 原始证据与复现", "",
               "四轮分别使用scale_experiments默认mixed、--profile combo-heavy、--profile triple-heavy、以及--profile triple-heavy --no-prune；均--repeat 3。每轮目录有独立run_id、manifest、runner-source.py、observations.jsonl、summary.json与latency.svg。目录已存在时拒绝覆盖。完整命令及A/B需求见 ../../PHASE2-INTEGRATION.md。", "",
               "performance.png/svg/pdf为同一数据的导出曲线，render_report.py仅依赖报告环境的matplotlib，不是产品启动依赖。没有安装任何外部Skill。"]
    (HERE / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(json.dumps(combined, ensure_ascii=False))


if __name__ == "__main__":
    main()
