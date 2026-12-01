# NutriCampus — 全组 AI 开发证据记录补充指令 v1

适用成员：A/B/C/D/E；仓库：https://github.com/hiur2233/NutriCampus

## 1. 执行原则

这是原开发任务的补充，不是新开发任务。继承当前成果，继续负责原任务，不重新规划或重复开发。先读取最新 main 的 AGENTS.md、TASKS.md、本人任务包，以及组长发布的证据记录规范（如已存在）。如规范尚未合并，先按本文件记录，不阻塞开发；合并后按正式格式转换，避免重复计数。

仅记录实际发生、能够核验的事实。无法确定的字段填 null 或明确标注未知；没有使用的技术不得算作已使用。不得为了统计数量而额外安装无关 Skills、创建无用 Agent 或反复调用模型。

## 2. 任务和文件边界

| 成员 | 任务 | 代码范围 |
|---|---|---|
| A | TASK-008；另按正式任务板承担总控与交付 | contracts/、services/api/（不含 optimization/）、tests/backend/ 及已授权公共文件 |
| B | TASK-009 | agents/、tests/agents/ |
| C | TASK-010 | services/api/optimization/、tests/optimization/ |
| D | TASK-011 | apps/web/、tests/frontend/ |
| E | TASK-003、TASK-012 | datasets/、knowledge/、experiments/cases/ |

原有任务包和最新正式协议优先。只追加本人任务日志 `docs/logs/TASK-编号.md`。建议新增的结构化记录路径为 `docs/evidence/A/` 至 `docs/evidence/E/` 下的 `TASK-编号.jsonl`，以组长最终批准的路径为准。不得写其他成员的记录、全局统计文件、公共脚本或其他业务模块。涉及公共协议、依赖和跨模块变更，先交 A 审核。每个任务独立分支、PR，不直接推送 main。

## 3. 必须记录的内容

- `model`：实际模型名称（未知则 null）、平台、用途；区分开发使用的模型和产品运行时 API 模型。
- `skill`：名称、来源链接/路径、版本（已知时）、加载方式（原生/手动读取）、具体执行步骤、成果及验证。推荐、安装与实际使用分别记录，不混计。
- `dev_agent`：实际创建或调用的开发子 Agent、职责、产出及验证。仅在提示词中扮演角色不算真实子 Agent。
- `product_agent`：产品运行的真实 Agent/工作流节点、工具调用、结构化输出和运行证据；区分模型驱动节点与确定性函数，不索取或保存隐藏推理。
- `prompt`：关键提示词版本、用途、脱敏内容或文件位置、迭代原因和实测效果。保存代表性版本即可。
- `tool`：实际使用的开发工具、框架和库、版本、命令或作用。框架、工具不计入 Skill 数量。
- `algorithm`：实际实现的算法/AI 技术、输入输出、硬软约束、评价方式、代码位置、验证结果。区分计划和已实现。
- `code`：关键代码变更、任务、Commit/PR、运行方式及成果；Git 行数仅反映变更量，不代表 AI 生成比例。
- `bugfix`：错误现象、复现步骤、根因、修复及回归测试。
- `data`：来源、许可、记录数量、核验状态、未知字段；区分真实采集、公开、估算、演示、测试数据。
- `model_call`：真实 API 请求的唯一运行 ID、模型、成功/失败、耗时、Token、费用及币种（只有供应商或可靠记录支持时填写），不得从订阅额度推算 API 费用。测试替身单独标记。
- `test`：运行 ID、测试命令、环境、用例范围、通过/失败/跳过数、实际输出位置。未执行不能标记通过。
- `experiment`：运行 ID、基线/方法、数据版本、样本数、参数、评价指标及原始结果；区分预期与实际结果。同一实验重复运行保留不同运行 ID。
- `human`：组员实际参与的数据核验、关键决策、审批、修改和验收。
- `visual`：真实运行截图、界面迭代、演示视频或相关证据路径；参考图与真实截图分开。

## 4. 结构化记录格式（JSONL）

每行一个 JSON 对象，UTF-8 编码。以下是格式示例，非真实项目记录，不得直接写入统计文件。

```json
{"event_id":"TASK-011-D-example-001","task_id":"TASK-011","member":"D","timestamp":"2026-12-01T13:30:00+08:00","category":"skill","name":"frontend-design","platform":"Codex","model":null,"source":null,"version":null,"status":"used","mode":"native","environment":"development","description":"示例：执行界面设计规范","outcome":"示例：完成界面布局调整","evidence":[],"metrics":{},"limitations":"格式示例，不计入统计"}
```

必填字段：event_id、task_id、member、timestamp、category、name、status、description。其他字段可为 null 或空对象/数组；正式 schema 以 A 发布版本为准。

- event_id 全局唯一且稳定，建议使用任务编号-成员-日期-序号；修正记录时沿用 ID，不把同一执行重复计数。
- timestamp 使用实际日期时间和时区。
- status 建议枚举：planned、installed、used、verified、failed、not_used。仅 used/verified 代表已使用；failed 记录实际尝试但不算成功。
- mode 可填 native、manual、live、mock、demo、local 等合适类型；environment 区分 development、product_runtime、test。
- evidence 为仓库相对路径、PR/Commit 链接或可核验的脱敏日志引用；尚未提交时记录已有文件位置，不编造 Commit。
- metrics 按类别记录实际指标，例如 run_id、duration_ms、input_tokens、output_tokens、cost、currency、passed、failed、skipped、sample_count；未知填 null，不把未知写成 0。所有金额、耗时、数量注明单位。
- 不把本文件中的示例、计划任务、Mock 数据或测试预期作为实际成功记录。一个事件可以引用多个证据；同一实际调用不要因多份日志或截图重复计数。

## 5. 记录时机及证据要求

开工时检查实际可用的模型、工具和 Skills；关键开发节点、真实调用、测试和修复完成后及时追加记录；提交 PR 前核对证据、任务范围及记录完整性。普通重复操作可以按真实可核验的批次记录，但不得估算次数冒充实际调用。记录成本应低于开发成本，不必保存所有聊天内容。

每次 PR 说明附简短摘要：本次完成、实际使用的 AI/Skills/Agents、运行测试、证据位置、失败及未验证项、人工核验。保持原有任务日志；结构化记录只用于自动统计，避免复制大量叙述。若没有使用 Skill 或子 Agent，明确说明未使用，无需强行凑数。

## 6. 安全与真实性

禁止保存 API Key、Authorization 请求头、Cookie、个人健康记录、学生个人信息、未经许可的照片、隐藏推理或敏感原始请求响应。公开仓库只保留可公开脱敏证据。真实数据的营养未知值不得伪造；Mock、演示和真实模型调用必须区分。不要声称已运行实际未运行的命令或测试。

## 7. 最终交付

继续完成原开发任务，并随对应任务 PR 提交本人日志及结构化记录。组长负责全局汇总，不要求各组自行生成总表或 PPT。若无法操作文件/GitHub（例如普通网页 DeepSeek），输出完整 UTF-8 JSONL 内容、日志内容及建议保存路径，由成员手动保存和提交；不要声称已经上传或运行。

如已开始开发，请从能够核实的已有记录补录，并注明证据与补录日期；无法核验的过去操作保留未知。不要重新运行昂贵调用只为补记录。