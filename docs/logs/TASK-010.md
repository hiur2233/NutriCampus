# TASK-010 · C 组正式开发记录

## 2026-12-02 · 实现与验证

本次从最新 main `7e684c9955889f8fac080aaa835ec8a5dcc5a0ca` 克隆，已通过历史确认 PR #2 合并。独立分支 `task/TASK-010-optimization`；开工前远端没有同编号分支。正式任务板为 C 待开始，由 A 更新状态，本组不改公共表。

完整读取两份用户附件，以及 README、AI_START_HERE、AGENTS、TASKS、PROJECT_STATUS、DECISION_LOG、CONTRIBUTING、本组任务包、contracts/API.md、contracts/mock.json、prompts/AI-DEVELOPMENT-RECORD.md、docs/evidence/schema.json 和成员规范、reports/experiments/README.md。另读 core.py、integrations.py、server 测试、A 实验实现与 V3 原始 HTML。旧 CONTRIBUTING 的自行领取文字已被 AGENTS/任务包的 A 统一管理新规则覆盖。

只写 services/api/optimization/、tests/optimization/、本日志，以及正式证据规范明确授予 C 的 docs/evidence/C/TASK-010.jsonl。附加文件与公共代码均只读。无需改共享合同/依赖，OR-Tools 依赖清单置于 C 模块内部；接入 A 现有环境变量。

### 实际交付

- CP-SAT 二元供餐/食堂/餐盘模式建模，保留精确枚举。预算、供应、食堂、明确排除与未知配料、ID、结构和不重复均为硬约束。
- 首选方案与 A 的 `(-保留数,-运动偏好,整数分价格)` 目标一致；同主目标的备选减少重复。重用 A 的食品类别目标与 V3 营养模板，独立校验器不导入求解或候选过滤代码。
- validate_plan 重算权威价格；无解/错参/超时分开，v1 degraded 保留时限含义；缺少可选依赖才使用有时限枚举，不将回退记为 CP-SAT 实验。
- 采集和混合餐盘营养保持未知，未实现未经批准的配方协议扩展。现有来源不支持真实测量、个人营养处方或临床结论。
- 提供 TASK-006 签名适配和本组规模实验程序，原始结果与 manifest/数据及代码哈希保存在 C 自有目录。

算法/运行说明：services/api/optimization/README.md。

### 真实 AI、工具和协作

平台为 ChatGPT Work/Codex；系统标识为 GPT-6 系列，精确部署版本不可核实，结构化 model 字段 null。产品运行不调用 LLM、RAG、视觉或产品 Agent；开发调用 token/费用未知，没有将订阅额度换算 API 费用。

实际手动读取并使用 browser:control-browser（skill://plugin_connector_1p_51c1ba70f47481919149861084681943/control-browser/SKILL.md，版本未知）：读取完整操作文档，经用户已登录浏览器查看仓库编辑入口。仅为提交路径检查，未改变业务代码。没有安装外部 Skill；未声称使用不可用的 TDD/debug/verification 命名 Skills。工具：git、gh、Python unittest、pip、OR-Tools 9.15.6755、apply_patch、官方 OR-Tools 文档检索。框架/库不算 Skill。

实际创建三个开发子 Agent（均继承上下文，精确模型未知）：

| 实际 Agent | 限定职责 | 文件与实测 |
|---|---|---|
| /root/independent_validator | 从合同独立检查条件、菜单与餐盘 | validation.py 与 test_validation.py；独立运行16测试通过 |
| /root/experiment_harness | 规模对照、穷举参考、TASK-006适配、实验测试 | experiments.py 与 test_experiments.py；5测试通过，保存原 runner 源码并核对哈希 |
| /root/solver_tests | 独立审阅求解器、验收测试与真实本机HTTP | test_solver.py；21测试通过，未发现实质性求解缺陷 |

主线程负责 CP-SAT/枚举、营养封装、集成、完整验证和交付；未冒称子 Agent 为产品多智能体节点。

关键提示词 v1：用户正式 TASK-010 指令及两份附件；子任务显式限制文件所有权、禁止修改 A/core、对照 API v1 和独立穷举、区分真实 CP 与替身/时限。v2：实验程序在写目录前检查参数，最大时限与求解器统一60秒，并添加实测 CLI/防覆盖/异常统计回归。代表性提示在本段记录，不保存隐藏推理。

### 已执行测试与实验

`python -m unittest discover -s tests/optimization -v`：42 passed，0 failed，0 skipped；真实原始输出 results/verification-20261202/optimization-tests.txt。覆盖两个求解器、非法输入、所有硬约束、独立小样穷举、主目标、多样性、保留度、不变输入、营养来源、缺依赖、真实极短时限、UNKNOWN/FEASIBLE/MODEL_INVALID 替身、A 适配和真实本机 HTTP/SQLite。替身用例明确属于故障注入，不算真实故障供应商调用。

`python -m unittest discover -s tests/backend -v`：26 passed，0 failed，0 skipped；输出 results/verification-20261202/backend-tests.txt。环境详见同目录 environment.json。

初轮 `python -m services.api.optimization.experiments --out services/api/optimization/results/local-20261202 --repeat 3 --time-limit-s 5`：运行 ID `TASK-010-20261202T002019Z-147cb2b2`，432/432通过，216对双方通过，135对可行目标全部一致，返回方案硬约束违规数0。V3演示27菜与6/12/60/150/300合成菜，不是 E 冻结集。runner 参数校验随后修复；该轮原 runner 已保存为 local-20261202/runner-source.py，SHA256严格匹配该轮manifest，避免用新源码冒充旧实验。

`python -m reports.experiments.run --adapter optimization:cp_sat=services.api.optimization.experiments:cp_sat_evaluate --settings services/api/optimization/evaluation-settings.json --out services/api/optimization/results/task006-20261202 --repeat 3`：A 框架13题，63条实际观测63通过；15条缺其他组适配器 blocked，未计通过。timeout_double 为 A 的受控故障替身，未调用模型。其余实验种类无题集/未接入不冒报完成。

实测问题：实验 CLI 曾允许至300秒而求解器仅允许至60秒，已对齐并补充参数拒绝、不覆盖和失败计数测试。该缺陷在独立审查中发现；未伪造失败测试记录。

### 数据、人工核验与未测范围

只用仓库已有 V3 27条演示菜单、合同夹具和明确标记的合成/随机测试数据；未采集任何个人或校园新资料。人类实际操作仅有本次用户授权和提供附件；未宣称组长审批、E 标注或人工营养核验完成。E 的冻结测试集、真实核验菜单、Windows答辩机性能与A/B/D/E最终联调仍待对应成员交付/审核。

### GitHub 发布限制

实际 `gh auth status` 显示 CLI 未登录。浏览器已读仓库可见编辑入口，尝试文件选择传输超时，随后工具报告被应用配置阻止；未在 main 提交文件，也未声称上传成功。发布结果以本日志后续追加内容为准。

### 冻结源码后的最终复跑

已先将源码与首轮证据提交为本地提交 `c1e0dbd9d9dec1c6798787ab2ab7c783be76500b`，再从该干净提交复跑：

`python -m services.api.optimization.experiments --out services/api/optimization/results/final-20261202 --repeat 3 --time-limit-s 5`

运行 ID `TASK-010-20261202T002621Z-0f7b3c32`，manifest.git_dirty=false，当前所有实现源码SHA与manifest一致。432/432通过，216对双方通过，135对可行首选目标全部一致；返回方案0预算违例、0硬约束违例、0超时。初轮和最终轮分别保留各自运行ID，未重复计为同一事件。

| 菜量/数据性质 | 后端 | 实际观测数 | p50 毫秒 | p95 毫秒 |
|---|---|---:|---:|---:|
| 27 / V3演示 | 枚举 | 36 | 2.162 | 2.782 |
| 27 / V3演示 | CP-SAT | 36 | 4.553 | 6.188 |
| 300 / 合成测试 | 枚举 | 36 | 502.457 | 757.656 |
| 300 / 合成测试 | CP-SAT | 36 | 44.038 | 52.797 |

各组混合12种条件，其中包含已知无解，不能当作纯可行场景速度排名。首次CP冷导入最大296.878毫秒，保留在原始记录；不得只报p50掩盖冷启动。性能结论仅限本机合成开发样例，无真实菜单/Windows泛化保证。

实际执行 `GIT_TERMINAL_PROMPT=0 git push -u origin task/TASK-010-optimization` 返回128，未获得GitHub用户名凭据。未创建远端分支或PR。PR完整说明保存在本模块PR.md，最终补丁/离线Git包由交付目录提供。发布失败不影响已经完成的本地实现、测试和证据，后续恢复仓库写访问即可提交，不需要重新开发。

提交前执行 `python scripts/validate_evidence.py`：58条全仓事件通过，其中本次C组新增21条；未修改全局汇总。`git diff --check` 通过。未产生PR URL，发布状态如实保留失败。
