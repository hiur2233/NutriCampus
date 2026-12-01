# TASK-006 实验评价框架与基线

2026-12-01T21:57:39+08:00
基线 main 为 14cb518（含 PR #7）。阅读 API v1、TASKS、E 组任务包和仓库证据记录指令。E 组题集和答案继续放在其所有的 experiments/cases/。本次只用 V3 演示菜单及 A 组冒烟场景。题集交接格式和可核验标签定义已写入实验协议，尚无 E 的确认题集。

开发模型 GPT-6.2-sol，使用 GitHub、Git 工作树、Python、SQLite、unittest。检查可用 Skills，本轮未使用专门 Skill 或开发子 Agent。没有外部 API 调用。本轮指令为用户的《TASK-006 人工智能实验准备》，依据正式证据 Schema 记录。

实测命令 python -m reports.experiments.run --out reports/experiments/results/demo-smoke-20261201 --repeat 3。13 个冒烟场景，39 次实测通过，39 条未接入变体未运行。精确枚举 24 次通过，45 个候选结果零硬约束违例。HTTP 12 次真实本机响应和 3 次受控超时替身均通过。没有规则/LLM、CP-SAT、Agent 或 RAG 对比结果。测试日志见 TASK-006-regression.txt。Windows 重跑时，旧测试在服务按 Content-Length 提前拒绝后继续发送大请求体，偶发连接中止。改为仅发送超限声明，明确验证无需读取请求体即可返回 413。后端与证据回归实际通过 26 项。用量和费用均不填估计值。
