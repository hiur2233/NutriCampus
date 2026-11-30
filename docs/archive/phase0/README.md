# 膳知 · NutriCampus｜Phase 0 筹备包
版本：0.1｜2026-11-30（北京时间）｜状态：待用户审核，不代表获准开发。

先读 [中文筹备报告](PHASE0_REPORT.md)，再按下表执行。本文档包仅包含审查、研究、规范与模板；没有系统实现、模型接入或实验结果承诺。

| 文档 | 用途 |
|---|---|
| [原型审查](docs/PROTOTYPE_AUDIT.md) | 10项审查、代码位置、已运行核验与缺陷 |
| [需求与路线](docs/PROJECT_PLAN.md) | 功能优先级、阶段门槛、风险、待确认条件 |
| [技术与模型](docs/TECH_RESEARCH.md) | 技术原理、比较、API成本及Windows准备 |
| [架构与Agent](docs/ARCHITECTURE.md) | 初步架构、状态协议、优化模型、失败处理 |
| [数据规范](docs/DATA_SPECIFICATION.md) | 采集、清洗、营养估算、知识库、初步数据库 |
| [Skills清单](docs/SKILLS_USAGE.md) | 实际可用情况、外部来源、专属Skill设计 |
| [UI规划](docs/UI_DESIGN.md) | 参考、页面、视觉规范、交互与图表 |
| [实验与测试](docs/EVALUATION_PLAN.md) | 基线、指标、数据拆分、复现与验收 |
| [AI过程记录](docs/AI_DEVELOPMENT_LOG.md) | 本轮真实记录、提示词、决策、后续记录格式 |
| [来源目录](docs/SOURCES.md) | 官方链接、核验范围与失败记录 |
| [执行清单](templates/NEXT_PHASE_CHECKLIST.md) | 供用户审核及后续执行 |
| [工程规则草案](templates/AGENTS.md.draft) | 审核后才放入正式仓库AGENTS.md |
| templates/*.csv | 菜单采集、证据、实验结果的空表头 |
| evidence/prototype-checks.json | 本轮原型函数的实际运行输出 |

文档合并：REQUIREMENTS并入PROJECT_PLAN；AGENT_DESIGN并入ARCHITECTURE；PROMPTS与DECISION_LOG并入AI_DEVELOPMENT_LOG；未来TEST_REPORT和EVALUATION_REPORT有真实执行后再创建，不用空“已通过”报告占位。
原始HTML仍在原位置，未替换、未修改。evidence仅记录审查，不包含API密钥或个人健康档案。

