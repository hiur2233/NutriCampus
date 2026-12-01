# 膳知 · 七天版上下文
GitHub main 是统一工程中心。目标是依据真实校园菜单和硬约束完成可解释单餐推荐与对话换菜。Phase 0.5 已合并。七天开发以 contracts/API.md 和 contracts/mock.json 为唯一接口基线。本合同经组长审核合并后并行实施。

A：冻结协议、提供 SQLite 菜单和本地 HTTP 服务、集成三段工作流，负责最终课程报告/PPT/讲稿。 任务指令见 taskpacks/A-CONTROL-BACKEND.md。

B：实现 Supervisor、Planning、Review 的真实决策与工具事件；对话换菜、BM25 引用及菜单价目表识别。 任务指令见 taskpacks/B-AGENT.md。

C：复用现有枚举与营养逻辑，建立 CSP、CP-SAT 优化与独立校验。 任务指令见 taskpacks/C-OPTIMIZATION.md。

D：开发响应式配餐工作台、自然语言换菜、营养区间和可展开的真实执行事件。 任务指令见 taskpacks/D-FRONTEND.md。

E：采集菜单价目表与窗口信息，提供清洗数据、知识证据和实验样例。 任务指令见 taskpacks/E-DATA.md。

各组只写任务包授权目录与独立日志。状态读 TASKS.md，排期读 PROJECT_STATUS.md，变更读 DECISION_LOG.md。采价目表、窗口、价格单位与套餐规格。演示数据与真实数据分开，真实模型调用需要授权。测试、Skills 和 Agent 使用据实留证。A 同步更新本摘要及版本对应的主文档。