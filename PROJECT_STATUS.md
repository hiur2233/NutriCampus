# NutriCampus 项目状态

截至 2026-12-05（北京时间），业务功能冻结。产品基线为 [8cfc397](https://github.com/hiur2233/NutriCampus/commit/8cfc3975d6e5263a3d37b3de1bc4e1f5e3ecfd10)，[全局 CI 六项通过](https://github.com/hiur2233/NutriCampus/actions/runs/47480885671)。最终交付审计只整理实验、统计和文档。

| 状态 | 可核对的范围 |
|---|---|
| 已完成 | 校园参考及演示独立模式，同源工作台，SQLite，CP-SAT 和枚举回退，多轮约束继承，知识问答与来源，图片草稿入口，Windows 启动 |
| 已完成 | 冻结版以真实 Edge、HTTP 和 CP-SAT 验证家和堂 20 元不吃辣，两个换菜轮次以及 Review 失败后可应用餐盘。Review 使用模型替身 |
| 已完成 | E 组 1,479 条 OCR，1,197 道参考菜单，282 条候选隔离。973 条可用于参考不辣筛选。正式知识库 9 条获准教育片段 |
| 部分完成 | 早期真实浏览器验证了自由文本、首轮换菜和 BM25 来源；历史第二轮降级原样保留。冻结版真实模型连续两轮未复测 |
| 部分完成 | TASK-006 保留意图与 RAG 真模型结果、求解器对照及故障回归。单次 LLM vs Agent 的正式付费批次取消 |
| 未验证 | 实时供应、精确分量和配料、个人营养处方、校园原始照片的广泛再发布、答辩机现场安装。课程报告与 PPT 待后续指令 |

[操作与安装](reports/delivery/OPERATIONS.md) · [归档清单](reports/delivery/INDEX.md) · [项目决策](DECISION_LOG.md)
