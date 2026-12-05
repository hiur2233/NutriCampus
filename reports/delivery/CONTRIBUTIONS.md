# 成员贡献与 AI 开发证据

证据事件用于追溯工作，提交数、截图数与模型调用量均不作为个人工时或贡献权重。

| 组 | 实际交付 | 已有使用证据 |
|---|---|---|
| A | 公共 API、HTTP/SQLite、校园导入和来源、全栈联调与冻结、正式对照和证据工具 | Codex Work，记录的 GPT-6.1-sol / GPT-6.2-sol / GPT-6.2-astra，Library 读取；有 backend、validate、summary 子 Agent 事件。Python、PowerShell、GitHub CI、Edge。提示词包括任务分工、合同边界和实验运行 |
| B | Supervisor、Planning、Review、BM25、图片草稿、真实调用用量和换菜降级 | 官方 DeepSeek Flash 文本、JSON 和合成菜单视觉，Chrome CDP、测试替身和专用提示词。插件管理技能有实际记录；电脑使用技能在日志中注明仅阅读，未运行其 Windows 自动化 |
| C | CP-SAT、枚举、独立校验、营养接口、规模实验和新版预算推荐 | Codex、OR-Tools、Python、Excel 兼容 CSV 和运行器，浏览器工作流及 Library 有分阶段记录。independent_validator、experiment_harness、solver_tests 在证据中登记；已查规则但没有实际使用的场次单列 |
| D | 工作台、菜单与详情、配餐和换菜、决策实验室、桌面移动端和降级餐盘 | Codex、原生前端、Edge CDP、HTTP 合同、ModelDouble 及根请求提示词。frontend-design 和开发子 Agent 在相关自报记录中标为未用 |
| E | 菜单、来源与核验、辣度依据、知识库、冻结题集和金标复核 | DeepSeek 连通性和开发日志；拆分 OCR 角色与独立复核 Agent 有事件，分组或上下文交付失败原样留存。Spreadsheets 记录为未用 |

产品 Agent 的 Supervisor、Planning、Review 分别承担意图核对、使用局部工具和解释。开发子 Agent 是研发协作证据，模型替身是测试工具，三者保持独立。未记录精确模型版本或实际工具执行时保留未知。

- [五组原始证据](../../docs/evidence/) · [贡献表](../generated/CONTRIBUTIONS_SUMMARY.csv) · [AI 开发统计](../generated/AI_DEVELOPMENT_SUMMARY.md)
- [模型](../generated/MODELS_SUMMARY.csv) · [用量](../generated/MODEL_USAGE_SUMMARY.csv) · [Skills](../generated/SKILLS_SUMMARY.csv) · [Agents](../generated/AGENTS_SUMMARY.csv)
- [提示词](../generated/PROMPTS_SUMMARY.md) · [技术及工具](../generated/TECHNIQUES_SUMMARY.md) · [全部证据索引](../generated/EVIDENCE_INDEX.md)
- [产品提示词源码](../../agents/workflow.py) · [BM25 执行逻辑](../../agents/rag.py) · [开发协作提示词](../../prompts/)
