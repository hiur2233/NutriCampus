# NutriCampus 产品 Agent · TASK-009

## 文字配餐

后端通过 `agents.run(payload, solve, menu)` 调用 Supervisor、Planning 和 Review。文字工作流保留已确认的预算、食堂、口味和排除项。换菜时前端使用 `previous_ids` 携带上轮餐盘。跨轮认定的限制应由调用方继续传入；需要提高已确认预算时，通过表单显式确认后再发请求。

Windows 启动时配置本机 `.env`，模型服务商为 deepseek、地址为 `https://api.deepseek.com`、文本模型以 E 核准为准。配置并获得额度后开启 `NUTRICAMPUS_ENABLE_LIVE=1`。推荐从仓库根目录使用演示库验收。

    python -m services.api.server --web-dir apps/web --port 8001 --menu-mode demo

## BM25 知识问答

`agents.rag.answer(question)` 用中文字符二元组和拉丁词做 BM25，返回答案、片段 ID、原始来源与适用范围。E 的片段必须同时符合 `verification_status=online_verified` 和逐片段 `human_review_status=approved`，并带有效 HTTPS 来源。草稿和未审批片段不会送给模型。如果没有审批语料或相关证据，会直接返回资料不足。

    python -m agents.rag "适合校园同学的一般膳食搭配有哪些？"

上述入口用本机模型配置；本轮没有在 A 的 HTTP v1 增加知识端点、引用字段或改变 `/api/chat` 返回。产品网页若要展示独立问答和引用，由 A 决定公共接入。实验中的无检索变体允许模型在空上下文作答，只用于对照。

## 菜单照片草稿

在 E 批准视觉额度的运行环境设置 `VISION_MODEL_ID=deepseek-flash`，再重启后台。网页已有的 `POST /api/menu-preview` 调用 `agents.preview(image_bytes, content_type)`，接收单张不超过 5 MiB 的 JPEG 或 PNG。返回字段是菜名、原始标价、单位、规格和档口；看不清可以留空。结果需要人工核对，菜单库由 A 的导入流程维护。模型不可用或配置未开启时，既有接口报告视觉不可用。

视觉实测与照片出处见 B 组任务日志。调用发给官方 DeepSeek，只使用允许外发的图片。用于实测的三行价目牌是合成测试图片。

## TASK-006 对照入口

| 变体 | 入口 |
|---|---|
| `intent:rules` | `agents.experiments:intent_rules` |
| `intent:llm` | `agents.experiments:intent_llm` |
| `workflow:single_llm` | `agents.experiments:workflow_single_llm` |
| `workflow:agent` | `agents.experiments:workflow_agent` |
| `rag:without_rag` | `agents.experiments:rag_without` |
| `rag:with_rag` | `agents.experiments:rag_with` |

这些入口接收 TASK-006 的 `input`，不读取金标。单次模型实验保留模型申报的 ID 和价格，交由评分器独立判分。Agent 复用产品文字工作流和 A 注入的求解器，记录实际调用量。RAG 两个对照使用同一答复提示。

`--settings` 对应规则使用 `mode:local`，实调用 `mode:live` 并记录 provider、model、prompt_version；替身标记 `mock`。调用样例使用 A 管理的运行器及已获准的题集。当前项目正式语料没有批准片段，暂不注册正式的 `rag:with_rag`；合成语料冒烟记录与正式语料明示区分。确认额度后再整批运行冻结题集。

    python -m reports.experiments.run --cases test-results/approved-cases.json --settings test-results/approved-settings.json --adapter intent:rules=agents.experiments:intent_rules --adapter intent:llm=agents.experiments:intent_llm --out test-results/intent-accepted --repeat 1

局部回归使用 `python -m unittest discover -s tests/agents -v`。现有测试替身不会触发真实供应商消耗。
