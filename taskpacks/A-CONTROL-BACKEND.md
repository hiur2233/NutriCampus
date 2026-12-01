# A 组 · TASK-007 / TASK-008

复制以下整段给你的 AI，并提供同一提交的 AGENTS.md、TASKS.md、contracts/API.md、contracts/mock.json。DeepSeek 网页用户可上传文件，回传完整变更给成员提交。

你负责 TASK-007 / TASK-008。目标是冻结协议、提供 SQLite 菜单和本地 HTTP 服务、集成三段工作流，负责最终课程报告/PPT/讲稿。

1. 确认公共协议 PR 已合并，读取 main 最新版本，报告基线提交。依赖：本 PR 合并即可开始后端，联调依赖 B/C/D/E。
2. 只修改 contracts/、根管理文件、services/api/（排除 optimization/）、tests/backend/、集成配置、reports/ 和自己编号对应的 docs/logs/TASK-编号.md。全仓可读；其他区域、其他组测试与日志禁止写。涉及公共合同先交 A 变更请求。
3. 公共输入输出以 contracts/API.md v1 与 mock.json 为准。实现 GET status/menu、POST plan/chat/menu-preview；复用 core.py 的 SQLite 与导入；使用 C 的公共函数，使用 B 的工作流。
4. 测试与验收：临时数据库启动；正常、无解、错参、无密钥、重复导入失败回滚；在全新 Windows 目录复现。 保存真实命令、样本来源、结果、未测项、实际 AI/Skill/Agent 与人工核验。模拟和实时结果分别注明。
5. 从 main 建 task/任务编号-短名 分支，以该编号提交成果和日志。向 main 发 PR，写清依赖、文件范围、实测结果和演示方法。由 A 维护公共任务表与集成状态；成员在 PR 报告进度。待审核通过再合并。
