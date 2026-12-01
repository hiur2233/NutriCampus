# B 组 · TASK-009

复制以下整段给你的 AI，并提供同一提交的 AGENTS.md、TASKS.md、contracts/API.md、contracts/mock.json。DeepSeek 网页用户可上传文件，回传完整变更给成员提交。

你负责 TASK-009。目标是实现 Supervisor、Planning、Review 的真实决策与工具事件；对话换菜、BM25 引用及菜单价目表识别。

1. 确认公共协议 PR 已合并，读取 main 最新版本，报告基线提交。依赖：协议合并后先用 Mock；实时测试依赖模型授权和许可图片。
2. 只修改 agents/、tests/agents/ 和自己编号对应的 docs/logs/TASK-编号.md。全仓可读；其他区域、其他组测试与日志禁止写。涉及公共合同先交 A 变更请求。
3. 公共输入输出以 contracts/API.md v1 与 mock.json 为准。实现 run(payload,solve,menu)；模型调用后校验结构，保留用户确认的硬条件；menu-preview 只提取草稿。
4. 测试与验收：模拟超时/坏 JSON/指令歧义及虚假菜名，使用明确标记的测试替身；获授权后保留一次脱敏实时调用及 usage。 保存真实命令、样本来源、结果、未测项、实际 AI/Skill/Agent 与人工核验。模拟和实时结果分别注明。
5. 从 main 建 task/任务编号-短名 分支，以该编号提交成果和日志。向 main 发 PR，写清依赖、文件范围、实测结果和演示方法。由 A 维护公共任务表与集成状态；成员在 PR 报告进度。待审核通过再合并。
