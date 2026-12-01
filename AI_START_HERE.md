# 让任意 AI 接入同一个项目

| AI 能力 | 成员操作 | 版本核对 |
|---|---|---|
| 能访问 GitHub | 给仓库链接、分支和任务编号，请 AI 逐个打开下列文件。私有仓库需使用具有访问权的账户和连接 | 让 AI 回报实际读到的提交或分支 |
| 能访问本地文件 | 克隆仓库，已有副本先切回 main 并执行 git pull --ff-only。在仓库根目录打开本地助手 | 用 git rev-parse --short HEAD 记录版本 |
| 只能读聊天附件 | 从同一提交下载 AI_CONTEXT.md、AGENTS.md、TASKS.md 和本任务相关资料；按需追加状态、决策和详细规范。粘贴初始化提示词 | 在消息中附分支名和 GitHub 页面显示的提交号，由成员核对 |

正式阅读顺序为 [项目背景](README.md) → [总控规范](AGENTS.md) → [阶段](PROJECT_STATUS.md) → [任务](TASKS.md) → [决定](DECISION_LOG.md) → [贡献流程](CONTRIBUTING.md)。只读网页工具可先用 [上下文摘要](AI_CONTEXT.md) 建立背景，涉及关键决策再补原文件。完整技术背景从 [Phase 0 索引](docs/archive/phase0/README.md) 按需取用。

复制 [首次接入提示词](prompts/AI_INITIALIZATION.md)。AI 应列出已获得的文件、当前阶段、允许做什么和任务缺口。无法读仓库时，只上传完成任务必需且允许分享的资料。由成员将 AI 给出的完整文件保存到任务分支，实际验证后发 PR。


当前五组已确定，按 [任务表](TASKS.md) 进入各自任务包。组员以任务分支和 PR 报告进度，A 统一更新任务表，取代此前自行编辑任务行的领取步骤。