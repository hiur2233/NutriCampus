# NutriCampus
基于多智能体协作与知识增强的校园智能膳食决策平台

膳知是大学生 AI 课程项目。学生输入预算、食堂、运动安排和口味，平台拟从真实供餐菜单中计算可行餐盘，支持对话换菜，并说明价格、营养估算与知识依据。

**当前为七天交付阶段。** 阶段变化见 [项目状态](PROJECT_STATUS.md)。首次参与请看[组员指南](docs/MEMBER_GUIDE.md)。使用任意 AI 请从 [AI 接入指南](AI_START_HERE.md) 开始。每次工作先查 [任务表](TASKS.md)。

| 目录 | 内容 |
|---|---|
| [docs/archive/phase0](docs/archive/phase0/README.md) | 原样归档的筹备报告、研究、规范、验证输出和空表 |
| [prototype](prototype/) | 校园营养搭子 V3 HTML 原件，下载后用浏览器打开本地演示 |
| [apps/web](apps/web/) · [services/api](services/api/) · [agents](agents/) | 前端、后端、产品智能体的职责与交接说明 |
| [skills](skills/) · [prompts](prompts/) | 可移植技能登记与五种协作提示词 |
| [datasets](datasets/) · [experiments](experiments/) · [tests](tests/) | 数据来源、实验记录、验收入口 |
| [docs/logs](docs/logs/) | 按任务保存的实际开发记录 |

正式决策见 [DECISION_LOG.md](DECISION_LOG.md)，协作流程见 [CONTRIBUTING.md](CONTRIBUTING.md)。从仓库根目录运行 `python -m services.api.server --port 8000` 启动本地 HTTP 与 SQLite 演示，可访问 [API 状态](http://127.0.0.1:8000/api/status)。环境、核验菜单导入和模块接入方式参见 [后端运行说明](services/api/README.md)。


当前五组已确定，按 [任务表](TASKS.md) 进入各自任务包。组员以任务分支和 PR 报告进度，A 统一更新任务表，取代此前自行编辑任务行的领取步骤。
