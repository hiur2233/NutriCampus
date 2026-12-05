# NutriCampus 最终交付清单

业务冻结版本为 [8cfc397](https://github.com/hiur2233/NutriCampus/commit/8cfc3975d6e5263a3d37b3de1bc4e1f5e3ecfd10)。交付内容包括系统、规则模式启动、正式实验和开发证据。课程报告及答辩 PPT 待下一阶段。

| 交付项 | 路径 | 内容 |
|---|---|---|
| 系统代码与接口 | [系统说明](SYSTEM.md) · [API v1](../../contracts/API.md) | 架构、AI 工作流、ER 图、技术栈和模块 |
| 安装与演示 | [操作手册](OPERATIONS.md) | Windows 一键启动、Ubuntu、离线配餐、对话和恢复 |
| 校园菜及来源 | [目录](../../services/api/campus_data/) · [辣度证据](../../datasets/menus/SPICY_LABELS_20261205.md) | 1,197 正式参考、282 未准入候选。PR #35 原包留在交付分支 |
| 实验 | [报告与图表](EXPERIMENTS.md) · [PR #33](https://github.com/hiur2233/NutriCampus/pull/33) | 意图、约束优化、BM25、故障及已取消的真实 Agent 付费批量 |
| 协作 | [A–E 组及 AI 工具](CONTRIBUTIONS.md) · [自动统计](../generated/) | 原事件、已验证使用和实际贡献 |
| 对账及公开范围 | [审计记录](AUDIT.md) | 账本一致性、脱敏、来源和权限边界 |

## 真实截图与答辩索引

| 素材 | 可证明的内容 | 证据 |
|---|---|---|
| 冻结版校园不辣、多轮换菜和降级 | Edge、正式 HTTP 和真实 CP-SAT。模型替身模拟第二轮 Review 失败。¥20 → ¥15 → ¥14，仍可预览和应用 | [6 张截图及验收 JSON](https://github.com/hiur2233/NutriCampus/actions/runs/47480885671/artifacts/15916021483) |
| 账户实调、首轮配餐和 RAG 来源 | 早期真实 DeepSeek 浏览器。自由文本、首轮换菜和知识引用通过。第二轮失败截图保留 | 组长原留存验收证据包 NutriCampus-Final-Evidence-20261205.zip · [脱敏回执](browser-model-receipts.json) |
| 桌面、移动及降级状态 | 浏览器回归，模型替身与规则模式 | [D 组截图](../../tests/frontend/evidence/) · [D 组任务日志](../../docs/logs/TASK-011.md) |
| 约束求解及研究图 | 1197 道校园参考快照的一致目标配对实验 | [延迟 SVG](../../services/api/optimization/results/real-reference-1197-20261202/latency.svg) |
| 真实模型小样本对照 | 冻结意图和知识问答，含失败与缺测 | [意图 SVG](../experiments/results/task006-live-first-20261205/01-intent.svg) · [RAG SVG](../experiments/results/task006-live-first-20261205/completion/03-rag-complete.svg) |

GitHub Actions 构件用于定位冻结版本的原始截图，D 组仓库内截图提供长期留存。早期源图和冻结版有不同代码基线。制作答辩素材时应保留截图的模式、日期和验收上下文。
