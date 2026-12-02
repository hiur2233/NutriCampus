# TASK-009 · 第一阶段：文字配餐工作流

基线 main：`7e684c9955889f8fac080aaa835ec8a5dcc5a0ca`。只实现 B 的文字闭环，不复制 A 的数据库、C 的算法或 D 的界面。

## 接入 A 的现有适配器

在后端环境配置 `NUTRICAMPUS_AGENT_MODULE=agents`。默认不启用真实调用。获小组授权并配置好 `MODEL_PROVIDER`、`MODEL_BASE_URL`、`TEXT_MODEL_ID`、`MODEL_API_KEY` 后，设置 `NUTRICAMPUS_ENABLE_LIVE=1`。无需更改 A 文件或增加共享依赖。

接口为 `agents.run(payload, solve, menu)`。`menu()` 读取一次快照，`solve(payload, dishes)` 使用 A 注入的 C/基线实现。金额均为人民币整数分。

## 运行步骤不是三个开发子 Agent

- Supervisor：模型驱动的结构化意图识别，保留用户确认条件；歧义、改食堂、放宽既定口味或提高预算时追问，要求表单确认。
- Planning：确定性调度节点，调用注入求解工具；自身不实现第二套算法。
- Review：复用 A 的 `validate_plan` 独立复核，再由模型生成简短一般饮食解释；价格、菜品、营养仍保留工具结果。解释中的数字、链接及超范围词语受到额外拦截；不代表解释语义全部正确，仍需真实模型与人工验收。

每个实际执行的节点发出协议允许的 `{node,status,detail}`。没有虚构等待动画或未运行节点的成功事件。没有 LangGraph 依赖，采用标准库可追踪工作流，不能声称已使用 LangGraph 或三个自治智能体。

## 模型适配与证据

采用 OpenAI-compatible JSON Chat Completions，真实模型与平台兼容性待验证。必须使用 HTTPS，不允许凭据嵌入地址或自动重定向；请求有超时和响应大小上限。调用元数据只含唯一运行 ID、服务商、模型、成功/失败、耗时及供应商返回的 usage；费用未知为 null。日志不写密钥、请求头、用户原文、供应商原始错误或隐藏推理。测试传输明确标记 mock，测试工作流使用 rule，不冒充 live_model。

没有配置/授权时不调用模型、不猜测自由文本、返回 degraded；坏 JSON、超时、工具失败、虚假菜品、金额不符、解释结构不符均不返回不可信方案。

## 与 A 需要对齐的后续事项

现有 A 外层以原始 payload 复核结果，所以 B 只自动收紧条件。放宽或替换原有硬条件需要在表单重新确认。新增会话状态、最终生效条件字段或引用字段必须先由 A 批准同步合同。

BM25 RAG 与菜单价目表识别尚未实现，不计入本阶段交付；依赖 E 的正式语料及视觉调用/图片许可。真实模型调用、实图 OCR、真实多模型比较均未执行。

## 本地验证

仓库根目录运行 `python -B -m unittest discover -s tests/agents -p "test_*.py" -v`。测试只使用标明的替身，不产生模型费用。产品代码仅 Python 标准库，复用已有 core 验证函数，不修改公共依赖。
