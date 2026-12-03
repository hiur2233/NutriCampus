# E 组实验题集与验收样例

`recommendation_cases_50.jsonl` 保留 50 条设计原稿，覆盖预算、
食堂、运动目标、口味、排除肉/蛋/菌菇、售罄、无解、矛盾、歧义和多轮换菜。
正式运行使用 `version/source/split/cases` JSON。

## 候选题集

- `development_v1.json`：30 条开发集。
- `holdout_v1.json`：20 条冻结集。
- `runtime_holdout_v1.json`：8 条枚举优化、5 条降级/HTTP、8 条 RAG 题。
- `REFERENCE_ANSWER_REVIEW_20261203.json`：最终复核参考答案及修正依据。
- `DEEPSEEK_CONNECTIVITY.md`：DeepSeek 认证与模型列表端点检查，不含密钥。

意图金标只使用 `contracts/API.md` 支持的正式槽位：
`budget_fen`、`canteen`、`taste`、`goal`、`prefs`、`excluded_ids` 和
`previous_ids`。无需额外语义时写入 `intent`；需要当前餐盘、售罄、明确排除、
追问或矛盾处理的题写入 `workflow`，并提供 `text`、`payload` 和同一版
`dishes`。不伪造不存在的 Conditions 字段，也不在无需 `goal` 的句子里补
“balanced”金标。

E 组已复核 50 条自然语言题与 8 条知识题。开发集的
`workflow-nc-nl-023` 使用 `needs_clarification`。开发集与冻结集题号不重叠。
运行时的菜单、条件、证据和公开结果见
`results/`，不得把 `blocked` 或 Mock 计为通过。

## A 组复核

当前运行器通过 30 条开发集、20 条冻结集和 21 条运行集的格式校验。运行集文件与历史实验、运行清单原样保留。参考答案复核只涵盖题集标签和知识证据。

运行方法与适配器见 [TASK-006 实验协议](../../reports/experiments/README.md)。B 的真实聊天补全、JSON 和工作流需单独验收。当前连通性只证明模型列表端点返回 HTTP 200。
