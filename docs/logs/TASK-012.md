# TASK-012 开发日志

成员：E

分支名称：`task/TASK-012-knowledge`。当前工作区从 GitHub 归档建立，没有可用的
clone 历史和写权限，因此尚未创建远端分支或 PR。

原始基线：`main@bf2687dd9a871eeccdccd7e07aacc1068a4b8e15`，2026-12-01。

2026-12-02 最新基线：`main@7e684c9955889f8fac080aaa835ec8a5dcc5a0ca`。

## 已读取资料

- `AGENTS.md`
- `TASKS.md`
- `contracts/API.md`
- `contracts/mock.json`
- `taskpacks/E-DATA.md`
- 用户附件 `E-DATA.md`
- 用户附件 `AI-DEVELOPMENT-RECORD.md`
- Phase 0 数据规范与评估计划
- `reports/experiments/README.md`
- `prompts/AI-DEVELOPMENT-RECORD.md`
- `docs/evidence/schema.json`

## 实际完成

1. 建立 11 条带唯一 ID 的 RAG 候选片段。
2. 本次在线核对 9 条，待核验 2 条，没有把未访问内容标为已验证。
3. 核对 WHO Healthy diet、Physical activity、Food safety 和 Five Keys 页面；
   记录标题、页面日期、页面 SHA256 和访问限制。
4. 中国营养学会指南标题与八准则内容通过可访问入口核对，但官方 HTTPS 仍有
   证书主体不匹配；状态保留 TLS 警告并等待人工复核。
5. FAO/WHO Codex 只核对门户入口，具体标准条款仍待核验。
6. USDA FoodData Central 访问失败，相关片段保持 `pending_online_review`，
   未使用任何 FDC 数值。
7. 将 50 条自然语言样例迁移到正式金额语义 `budget_fen`，运动目标映射为
   公共接口支持的 `balanced/strength/activity`。
8. 区分 `expected_result`、`actual_result` 和 `execution_status`；全部 50 条
   当前仍为 `not_run`，没有伪造真实模型结果。
9. 扩展验证器，检查知识来源、唯一 ID、核验时间、来源外键、样例覆盖和证据字段。
10. 将 50 条设计样例拆为 30 条开发集和 20 条冻结集。
11. 仅把明确映射到 v1 Conditions 的 13 条放入 `intent`；需要当前餐盘、售罄、
    排除、矛盾或澄清状态的 37 条放入 `workflow`，提供 `text`、`payload` 和
    同一版 `dishes`。
12. 冻结集包含 6 条意图和 14 条工作流题；开发集包含 7 条意图和 23 条工作流题。
    两份题集都覆盖预算、食堂、运动、口味、排除、售罄、无解、矛盾、歧义和
    多轮换菜。
13. 建立运行集：8 条优化、5 条降级/HTTP、8 条 RAG，共 21 条。
14. 使用 A 的 `reports.experiments.run` 实测运行集 3 次：39 个已测记录全部
    通过，87 个缺失适配器记录保持 blocked。
15. 使用同一运行器验证冻结自然语言集：40 个变体均明确 blocked，通过率为
    null。
16. 验证 DeepSeek 认证及 `/models` 端点：HTTP 200，2 个模型；未执行生成调用。

## 修改文件

- `knowledge/README.md`
- `knowledge/rag_snippets.json`
- `knowledge/dietary_guidelines.md`
- `knowledge/sports_nutrition_and_food_safety.md`
- `knowledge/SOURCE_REVIEW_20261201.md`
- `experiments/cases/README.md`
- `experiments/cases/recommendation_cases_50.jsonl`
- `experiments/cases/development_v1.json`
- `experiments/cases/holdout_v1.json`
- `experiments/cases/runtime_holdout_v1.json`
- `experiments/cases/results/runtime-holdout-20261202-v2/`
- `experiments/cases/results/nl-holdout-blocked-20261202-v2/`
- `experiments/cases/DEEPSEEK_CONNECTIVITY.md`
- `experiments/cases/validate_artifacts.mjs`
- `experiments/cases/validate_formal_cases.py`
- `datasets/sources/source_register.csv`
- `docs/logs/TASK-012.md`
- `docs/evidence/E/TASK-012.jsonl`

## 网络核验

实际使用 `curl.exe -sS -L --ssl-no-revoke` 直接访问公开页面，得到：

- WHO Healthy diet：HTTP 200，页面日期 2026-01-26。
- WHO Physical activity：重试后 HTTP 200，页面日期 2026-11-04。
- WHO Food safety：HTTP 200，页面日期 2026-06-04。
- WHO Five Keys：HTTP 200，页面未公开日期。
- 中国营养学会指南：HTTP 入口可访问并核对内容；HTTPS 证书异常。
- FAO/WHO Codex：重定向到 `https://codex.fao.org/`，入口 HTTP 200。
- USDA FDC：连接重置，未取得页面。

完整哈希、限制和命令见 `knowledge/SOURCE_REVIEW_20261201.md`。

## AI 与工具

- 平台：Codex 桌面端。
- 模型版本：运行环境未暴露可核验的模型标识，记录为 `null`。
- Skills：检查了本地可用 Skills；没有 test-driven-development 或
  systematic-debugging，Spreadsheets Skill 面向工作簿交付，不适用于本仓库 CSV
  测试夹具，因此未调用或安装外部 Skill。
- 开发子 Agent：创建只读审查 Agent `e_data_reviewer2`，检查正式题集、证据与
  文件所有权；发现的问题已用于修正金标分类、复现命令和结果基线。
- 产品模型：未调用。
- 实际工具：原生终端、PowerShell、Node.js 24.21.0、Python 3.13.9、
  GitHub REST API、`curl.exe`。

## 测试

初步运行与反例自测结果见 `docs/logs/TASK-003.md`；共享验证器在证据文件补齐后
执行最终验收。

## 未验证项

- 未完成营养专业人员人工审核。
- 中文摘要尚未由第二名复核人对照英文原文逐条签字。
- 未核验 FAO/WHO Codex 的具体过敏原或食品标准条款。
- 未取得 USDA FDC 数据，也未生成菜品营养估算。
- 未调用 B 组智能体或真实模型，50 条自然语言样例没有实际结果。
- 未创建 GitHub 远端分支或 PR。

## 最终验收

2026-12-01T16:49:36+08:00 使用 PowerShell 执行：

```powershell
node experiments/cases/validate_artifacts.mjs
node experiments/cases/validate_artifacts.mjs --self-test
python -m unittest discover -s tests/backend -p "test*.py" -v
python scripts/validate_evidence.py
python experiments/cases/validate_formal_cases.py
python -m reports.experiments.run --cases experiments/cases/runtime_holdout_v1.json --out experiments/cases/results/runtime-holdout-20261202-v2 --repeat 3
python -m reports.experiments.run --cases experiments/cases/holdout_v1.json --out experiments/cases/results/nl-holdout-blocked-20261202-v2 --repeat 1
```

结果：数据、知识、50 条样例和证据结构验证通过；6 个反例自测通过；现有后端
回归最终 11/11 通过。期间 413 大请求用例出现一次连接中止，单独连续运行
3/3 通过，完整套件随后恢复通过。50 条自然语言样例仍全部为 `not_run`，没有
真实模型调用结果。

2026-12-02 当前 main 结果：

- 后端回归：26/26 通过。
- 运行集：39 个已测记录全部通过；87 个 blocked。
- 冻结集：40 个变体全部 blocked，未把缺失适配器计成失败或通过。
- 正式题集验证器通过，开发/冻结题均覆盖任务要求的十类标签。
- DeepSeek `/models` 实测 HTTP 200，返回 2 个模型，未执行生成调用。
- 统一证据校验共 64 条事件通过，12 份自动汇总报告生成成功。

两次实验从 GitHub 归档快照运行，运行器的 `git_base` 初始为 `null`。随后依据
GitHub REST 返回的实测 main 提交，将结果 manifest 的 `git_base` 更正为
`7e684c9955889f8fac080aaa835ec8a5dcc5a0ca`；观测和汇总文件未改动。
