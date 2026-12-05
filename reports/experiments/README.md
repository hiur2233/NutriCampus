# TASK-006 人工智能实验协议

最终批次状态见 [实验对照归档](../delivery/EXPERIMENTS.md)。真实意图与 RAG 已完成。单次 LLM vs Agent 的正式付费批次取消，离线机制可复核。

从仓库根目录使用 Python 3.11+ 运行，无需模型或额外依赖即可复现实验基线。

```powershell
python -m reports.experiments.run --out test-results/task006-demo --repeat 3
python -m unittest discover -s tests/backend -v
```

运行生成 `manifest.json`、`observations.jsonl` 和 `summary.json`。每次指定新目录。清单记录 Git 基线、运行器文件哈希、规范化数据集 SHA-256、版本、系统和实际配置。逐条输出仅保存公开、用于评分的结果字段。退出码 0 表示本次已执行项均通过，1 表示有实测错误或不通过，2 表示参数/配置错误。缺少适配器为 `blocked`，无题集时列入 `without_cases`。缺测部分的通过率为 null。每份结果区分真实本机服务或算法、故障替身及接入者声明的实调。仅记录提供方返回的调用数、token 和费用，缺失指标不补零。

| 实验与变体 | 评分与报告口径 | 控制变量及交付 |
|---|---|---|
| `intent` · `rules` / `llm` | 按预期槽位类型与值比较，列表槽位按集合。报告槽位命中与整例全中，缺失字段扣分。预期中显式列出不应填的槽位与其规范值 | 两者用同一脱敏用户句、上下文、菜单和槽位约定。覆盖金额、否定、合并约束、歧义和换菜。B 提交规则与 LLM 意图入口，E 标注。 |
| `optimization` · `enumeration` / `cp_sat` | 预期状态命中，独立复核每个结果的预算、食堂、供应、排除、配料和价格。比较首个可行方案目标元组 `[-保留数, -偏好分, 价格分]`，按字典序越小越好，同目标的不同菜品不扣分 | 同菜单快照、条件、目标定义。记录 C 的线程、随机种子、时限及版本，按菜量分组。超时单列并计入未通过，不能算作证明确实无解。当前 27 菜只验证链路，不能推断规模性能。 |
| `workflow` · `single_llm` / `agent` | 比较成功状态、候选约束违例、输出价与权威价一致性、耗时，以及适配器提供的模型调用数和 token。对话要求额外排除的菜按 E 金标复核 | 固定模型版本、可见菜单、用户请求、初始约束与最终返回格式。单次 LLM 组只调用一次，无工具链。Agent 组可调用工具并另记调用量。报告已用预算，避免把更多调用的效果归因于同等成本。 |
| `rag` · `without_rag` / `with_rag` | 自动统计关键短语覆盖、越界短语、应拒答是否拒答。独立统计来源 ID 的命中、引用数、金标来源数，用于算引用精确率和召回率。人工对证据是否支持结论做盲审。短语命中是代理指标 | 固定问题、模型版本、输出限制和答复提示主体。只切换检索上下文，记录语料版本、检索参数及引用来源。覆盖常规问答、证据不足及校内无关问题。 |
| `degradation` · `http` / `provider_faults` | HTTP 状态、公开错误码及响应字段命中。检查没有把未经处理的用户约束悄悄换成规划结果。另看耗时、失败与回退迹象 | 本地 `http` 验证无配置、错误请求、OCR 不可用及受控超时替身。真实集成后由 B 的适配器注入超时、429、5xx、坏 JSON，固定重试预算，保留实际失败分类。不为故障注入另付费。 |

通过率分母为实际尝试数，适配器异常计失败，未接入不进分母。配对比较按题目与重复编号匹配，报告双方均通过、仅一方通过和均未通过。比较优化目标时只纳入两方均通过且都有可行解的配对。延迟 p50 用中位数，p95 用最近秩，单位毫秒，含完整适配调用路径，首次 HTTP 调用可能包含本地初始化。小样本只作冒烟；正式运行至少记录固定题集上的重复次数，轮换变体执行顺序。固定设备、Python、模块提交、数据哈希、提示词、模型参数及版本；报告观测数和波动。无供应商 seed 支持时保留未知，勿声称逐字复现。

## E 组题集与预期答案

E 组继续独占 `experiments/cases/`，A 的内置场景仅引用 V3 演示菜单，不占用正式题集目录。请 E 组在该目录提交同一版 JSON，一次冻结题目、量化目标与来源编号，A 在联调 PR 复核。E 组已交付开发集、冻结集及运行集，具体版本以各冻结清单为准。

- 顶层为 `version`、`source`、`split` 字符串，以及 `cases` 数组。单条为 `id`、`experiment`、`input`、`expected`；正式题另记脱敏的 `label_source` 与核验状态。题号全局唯一。将开发集与冻结测试集分开。输入中不附金标。
- 意图题的 `input.text` 提供用户句，可带 `payload` 和 `dishes`。金标为 `expected.slots` 对象，金额为分，集合槽位为字符串数组。
- 优化和工作流题的 `input.payload` 遵循 Conditions，`input.dishes` 为同一时刻的 v1 Dish 数组。金标 `expected.status` 由人工审定。对话文本置于 `payload.text`，另在 `expected.required_excluded_ids` 标出必须排除的 ID。
- 知识题的 `input.question` 为问题，金标为 `expected.facts`（每项是可接受别名列表）、`forbidden`、`sources`、`abstained`。请核验来源存档和适用范围。无来源可放空数组。
- 故障题输入为 `route`、`payload`（null 表示 GET）、`fault`。内置 HTTP 适配器支持 `offline` 和 `timeout_double`。金标为 `http_status`、需匹配的 `body` 顶层字段及可选 `error_code`。
- CSV、实际菜单、知识库与采集许可继续由 E 按数据规范发布。评估只读快照。公开结果仅使用许可题目和脱敏答案，不记录私密会话、原始供应商响应或凭据。

格式示例（仅为说明）：

```json
{"version":"example","source":"E 组核验记录编号","split":"holdout","cases":[{"id":"intent-001","experiment":"intent","input":{"text":"预算20元，不吃鸡蛋"},"expected":{"slots":{"budget_fen":2000,"prefs":["noEgg"]}}}]}
```

## B / C 实现接入

允许可信的本地 Python 模块通过 `--adapter 实验:变体=模块:函数` 接入。函数签名为 `evaluate(input) -> dict`，只接收输入副本。意图返回 `{"intent": {...}}`；优化和工作流返回 v1 结果；知识返回 `answer, citations, abstained`；故障返回 `http_status, body`。模型变体可附 `usage`，键为 `calls, input_tokens, output_tokens, cost, currency`。实调前须由团队确认预算与配置，平台密钥由 E 保管。测试替身明确登记 `mode: mock`。无外部适配器时只运行内置枚举和本机 HTTP。对 C 组 `solve(payload,dishes)` 的包装仅做签名适配，无需复制算法。

`--settings` JSON 顶层键与外部变体一一对应。每项有 `mode`（`local`、`mock`、`live`）及可查的配置。实调必填 `provider`、`model`、`prompt_version`，可记录 `implementation`、`corpus_version`、`seed`、`temperature`、`max_tokens`、`timeout_ms`、`attempt_limit`、`threads`。

示例调用（模块、题集和配置文件到位后替换路径）：

```powershell
python -m reports.experiments.run --cases experiments/cases/holdout.json --settings eval-settings.json --adapter optimization:cp_sat=module:cp_sat_eval --out test-results/cp-sat-vs-enum --repeat 3
```
