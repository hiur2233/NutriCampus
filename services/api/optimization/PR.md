# feat(TASK-010): 加入 CP-SAT 优化、独立硬约束校验及真实实验

Base: `main` · 开发基线 `7e684c9955889f8fac080aaa835ec8a5dcc5a0ca`

Head: `task/TASK-010-optimization`

当用户指定预算、食堂、排除配料或换菜要求时，C 模块从 A 注入的同一菜单快照选出可行餐盘并独立复核权威价格。CP-SAT 与精确枚举采用相同的保留度、运动类别偏好、价格目标；备选同分时减少重复。超时使用 v1 degraded，与证明无解分开；可选依赖缺失时明确回退有时限枚举。

改动仅为 `services/api/optimization/`、`tests/optimization/`、`docs/logs/TASK-010.md` 与正式授权的 `docs/evidence/C/TASK-010.jsonl`。继承 A 的类别偏好、营养模板、模块加载与实验框架，不修改公共合同、共享依赖或其他组模块。采集/混合餐盘营养保持未知；未开发未批准的配方来源协议。

验证：

- `python -m unittest discover -s tests/optimization -v`：42 passed，0 failed/skip，包含真实本机 HTTP/SQLite 接入、独立小样穷举、所有硬约束、时限与受控状态替身。
- `python -m unittest discover -s tests/backend -v`：26 passed，0 failed/skip。
- `python scripts/validate_evidence.py`：正式证据 Schema 校验通过。
- C 规模对照最终432/432通过，216对双方通过，135对可行首选目标全部一致，返回方案0硬约束/预算违规；27菜演示及6/12/60/150/300合成数据。初轮与最终轮分别保留原始结果和唯一运行ID。
- A 的 TASK-006 接入：63实际观测通过，15缺适配器blocked未算通过，其中3条timeout_double为受控替身。

源码冻结提交为本地 `c1e0dbd9d9dec1c6798787ab2ab7c783be76500b`；最终实验manifest记录该提交干净工作树及匹配的源码/数据哈希。全部原始输出见 `services/api/optimization/results/`，正式事件见 `docs/evidence/C/TASK-010.jsonl`。

实际开发平台为 ChatGPT Work/Codex；精确模型部署版本、token与费用未知。实际手动使用浏览器操作 Skill，未安装外部 Skill；三个真实开发子 Agent 分别承担独立校验、实验程序、求解验收测试。产品运行全为确定性函数与优化器，没有实调 LLM 或冒充产品 Agent。详见任务日志。

演示：安装本模块局部 requirements，设置 `NUTRICAMPUS_OPTIMIZER_MODULE=services.api.optimization` 后运行 A 已有服务，调用 `/api/plan`；也可直接调用导出的 `solve(payload,dishes)` 与 `validate_plan(ids,payload,dishes)`。实验命令及参数见模块 README。

限制与人工核验：E 冻结题集、核验真实菜单及Windows答辩机尚未提供/实测；未执行真实模型调用。真实源营养计算须待 A 批准来源字段。请 A 审核后维护 TASKS 状态，并决定是否将本组测试与可选依赖纳入公共 CI；本组未更改 workflow。人类已授权任务范围，但组长审核与最终人工验收尚未发生。

发布状态：本地开发与提交已完成；首次 push 因 GitHub CLI 未登录失败，浏览器备用上传超时后被应用设置阻止。此文件为可直接使用的 PR 正文，不代表 PR 已创建；登录后推送该分支并对 main 创建 PR，不直接推 main。
