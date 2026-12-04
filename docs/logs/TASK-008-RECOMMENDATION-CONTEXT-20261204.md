# TASK-008 · 多轮配餐接口验收

2026-12-04。基线 `349e26dcdff41340c66180376e96974aedbe0850`，C 组 PR #24 的审核提交为 `674a23ae09a5ec882010ec7db19fdc8722cd5ca0`。审查了 `BUDGET-FIRST-HANDOFF.md`、产品预算策略、历史及锁定参数、CP-SAT 与枚举超时及独立校验。该提交的六项 CI 通过，使用合并提交并保留 C 分支。

## Windows 实际回归

Python 3.13 与 OR-Tools 9.15.6755。使用真实 1197 条校园参考菜单重新导入临时 SQLite，通过本机 HTTP 验收。产品端使用 `budget_first_v2`。C 的旧冻结实验入口及历史资料保留原样。

| 场景 | 结果 |
| --- | --- |
| A，家和堂、30 元、口味不限、无忌口 | 连续 5 轮首推有 5 种。历史随请求传递，CP-SAT 返回的每盘独立复核通过。 |
| B，明确锁一道主食 | 该次返回的每盘包含指定 ID，通过预算和硬约束复核。 |
| C，保留当前盘的南昌拌粉并排除煎蛋 | Supervisor 与 Review 使用替身，B Planning 与 A HTTP 使用真实 C 求解器。当前餐盘分别选用两条同名菜的不同 ID。两次合计 6 盘都保留该轮 ID，排除煎蛋 `FOOD-20261202-0001`。 |
| D，边界、冲突和降级 | 保留与排除冲突为 HTTP 200 追问。格式错误和未知锁定编号为 400。预算不足、严格未知配料返回无解。20 盘合法，21 盘拒绝。真实极短时限空超时与替身模拟的超时可行盘均标为降级。异常及错误餐盘走独立复核和枚举备用。 |

测试 C 的供餐编号由已选餐盘解析。编号 `FOOD-20261202-0012` 返回 ¥30、¥30、¥10，编号 `FOOD-20261202-0367` 返回 ¥30、¥30、¥13。两轮使用同一文本。Windows 完整回归记录包括后端、Agent、优化器及前端合同测试。真实供应和配料继续按参考数据的已知状态展示。

复现命令为 `python -m unittest tests.optimization.test_http_recommendation_context -v`。常规 GitHub Actions 同时在 Windows 和 Ubuntu 执行该专项。真模型付费调用为 0。实际开发使用 Codex Work、GitHub、PowerShell、Python unittest、SQLite 和 OR-Tools。开发子 Agent 未启动。

接入指令见 [B 组](TASK-008-HANDOFF-B.md) 和 [D 组](TASK-008-HANDOFF-D.md)。
