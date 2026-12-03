# TASK-010 第二阶段规模实验与真实数据准入状态

源实现提交：`ff0c472`，开发基线 main@`6eda46d`。Linux / Python 3.12 / OR-Tools 9.15.6755；CPU、系统、时钟、源码与数据哈希见每轮 manifest。后续仅修正 TASK-006 CLI 的文档/配置，不改变四轮实测的求解与规模程序；已核对全部实现哈希与当前源码一致。

本报告27条为V3演示，100/300/500/1000/1479条为固定种子合成供餐记录。1479只匹配已知OCR候选数量，不是已经去重、可导入或已核验的真实菜单数量。没有真实快照，不报告真实校园性能或真实供餐覆盖。

每个菜单8种条件、每种3次重复，两后端交替执行，单线程seed0、相同目标与2秒活动预算。条件含预期无解的低预算，故可行率不等于求解完成率。冷导入计入完整延迟，但单独于活动搜索预算；mean/P50/P95/max均来自全部观测，没有删除不利或冷启动数据。

## 四轮完整结果

| 菜单结构与配置 | 实际观测 | 完成搜索/证明 | 未完成/超时 | 违规返回方案 | 已证明首选目标一致 |
|---|---:|---:|---:|---:|---:|
| Mixed / equivalent reduction | 288 | 288 | 0 | 0 | 126/126 |
| Combo-heavy / equivalent reduction | 288 | 288 | 0 | 0 | 126/126 |
| Triple-heavy / equivalent reduction | 288 | 288 | 0 | 0 | 126/126 |
| Triple-heavy / NO reduction | 288 | 211 | 77 | 0 | 67/67 |

合计1152条观测、1075条完成，77条超时未完成，0条返回方案违规；445/445对已证明首选目标一致。超时作为未完成计入分母，CLI对未缩减压力轮返回1；该退出码如实保留，不改写成全通过。

未缩减轮77次超时均来自枚举；CP-SAT该轮无超时。未缩减轮126对双方有可行盘，其中91对首选目标相同；67对双方首选已证最优且全部相同。其余59对至少一方首选未证最优，不能列入最优一致率；35对可行目标不同同样保留，不能只筛相同结果。备选未完成但首选已证最优时，独立记录primary_optimal及各plan_optimal。

## 1479条合成菜单的完整调用耗时

| 配置 | 后端 | n | 均值 ms | P50 ms | P95 ms | 最大 ms | 超时 |
|---|---|---:|---:|---:|---:|---:|---:|
| Mixed / equivalent reduction | cp_sat | 24 | 30.908 | 32.020 | 34.967 | 53.822 | 0 |
| Mixed / equivalent reduction | enumeration | 24 | 35.979 | 36.799 | 51.516 | 54.551 | 0 |
| Combo-heavy / equivalent reduction | cp_sat | 24 | 32.735 | 32.904 | 38.739 | 52.978 | 0 |
| Combo-heavy / equivalent reduction | enumeration | 24 | 38.650 | 37.485 | 59.974 | 79.487 | 0 |
| Triple-heavy / equivalent reduction | cp_sat | 24 | 32.635 | 33.819 | 44.702 | 52.799 | 0 |
| Triple-heavy / equivalent reduction | enumeration | 24 | 39.263 | 42.782 | 55.197 | 56.847 | 0 |
| Triple-heavy / NO reduction | cp_sat | 24 | 331.810 | 398.984 | 478.599 | 556.942 | 0 |
| Triple-heavy / NO reduction | enumeration | 24 | 1762.438 | 2010.364 | 2012.985 | 2013.649 | 21 |

各组n=24，混合不同条件，不能当作单一场景的绝对速度排名。全部规模、每个条件与目标的分组结果在comparison.csv及各轮summary.by_scenario中；小规模也保留枚举更快的观测，不宣称CP-SAT始终占优。

## 冷导入、建模及搜索

| 轮次首次CP调用 | 依赖导入 ms | 建模 ms | 搜索 ms | 复核 ms | 求解器总耗时 ms |
|---|---:|---:|---:|---:|---:|
| Mixed / equivalent reduction | 346.689 | 1.624 | 5.601 | 0.362 | 355.353 |
| Combo-heavy / equivalent reduction | 312.568 | 1.461 | 5.482 | 0.339 | 320.671 |
| Triple-heavy / equivalent reduction | 285.539 | 1.329 | 6.054 | 0.429 | 293.906 |
| Triple-heavy / NO reduction | 326.171 | 1.403 | 5.931 | 0.416 | 334.735 |

旧版源码将冷导入计入2秒预算，存在导入耗尽预算后直接降级的机制；新增受控5秒导入测试验证修复。A历史5.03秒观测缺少分段时间，不能断言冷启动是其唯一根因。本轮首次导入、建模、搜索与复核均有实测记录，完整外层耗时另包含调用方输入复制。

## 现有框架、联调与真实性边界

E的runtime_holdout_v1.json经TASK-006官方入口实跑：21题，63条观测通过，63条缺适配器blocked；其中8条优化与5条HTTP是演示合同夹具，8条RAG待人审。A保留内置枚举槽位，官方运行只挂C的CP适配，不用该不等预处理的延迟发布公平规模排名。未执行真实LLM/RAG，不调用DeepSeek。

独立回归覆盖1479合成菜单实际HTTP/SQLite的CP启用、完整套餐类别、未知配料、预算、重复ID与同名不同价、连续换菜、小样逐方案穷举、时限及独立复核。A参考分支测试仅用合成资料及明确标注的容量常量测试覆盖，不是已发布A修复或真实菜单。B对degraded的具体透传仍待B处理。

真实数据状态详见 ../phase2-verification-20261202/real-menu-status.json：未收到已授权行级快照，实际可导入完整规模未知，本轮真实菜单实验0次、通过率null。待A提供同版内部快照后用--snapshot及明确的snapshot-kind追加全新运行，不覆盖当前记录。

第二阶段Windows尚未实测；第一阶段A的Windows42/42不是本轮新源码验收。公开参考模式供应未知与内部资格映射由A管理，C不把unknown改成真实可售，也不把未知配料改为不含。

## 原始证据与复现

四轮分别使用scale_experiments默认mixed、--profile combo-heavy、--profile triple-heavy、以及--profile triple-heavy --no-prune；均--repeat 3。每轮目录有独立run_id、manifest、runner-source.py、observations.jsonl、summary.json与latency.svg。目录已存在时拒绝覆盖。完整命令及A/B需求见 ../../PHASE2-INTEGRATION.md。

performance.png/svg/pdf为同一数据的导出曲线，render_report.py仅依赖报告环境的matplotlib，不是产品启动依赖。没有安装任何外部Skill。
