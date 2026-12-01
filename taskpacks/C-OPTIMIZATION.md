# C 组 · TASK-010

复制以下整段给你的 AI，并提供同一提交的 AGENTS.md、TASKS.md、contracts/API.md、contracts/mock.json。DeepSeek 网页用户可上传文件，回传完整变更给成员提交。

你负责 TASK-010。目标是复用现有枚举与营养逻辑，建立 CSP、CP-SAT 优化与独立校验。

1. 确认公共协议 PR 已合并，读取 main 最新版本，报告基线提交。依赖：协议合并即可用 Mock，读取 services/api/core.py 已有基线。
2. 只修改 services/api/optimization/、tests/optimization/ 和自己编号对应的 docs/logs/TASK-编号.md。全仓可读；其他区域、其他组测试与日志禁止写。涉及公共合同先交 A 变更请求。
3. 公共输入输出以 contracts/API.md v1 与 mock.json 为准。实现 solve(payload,dishes) 和 validate_plan(ids,payload,dishes)，由 A 注入菜单。以整数分计价；候选排序纳入运动目标与换菜保留度。
4. 测试与验收：覆盖低预算、售罄、跨食堂、明确排除且配料未知；小样与穷举核对，超时区别于无解；无来源营养值保持未知。 保存真实命令、样本来源、结果、未测项、实际 AI/Skill/Agent 与人工核验。模拟和实时结果分别注明。
5. 从 main 建 task/任务编号-短名 分支，以该编号提交成果和日志。向 main 发 PR，写清依赖、文件范围、实测结果和演示方法。由 A 维护公共任务表与集成状态；成员在 PR 报告进度。待审核通过再合并。
