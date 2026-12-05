# 单餐接口 v1 · 组长维护
传输使用同源 HTTP JSON UTF-8；金额为人民币整数分。统一样例见 [mock.json](mock.json)。样例为人工构造的演示合同，不是实际调用。单机架构采用浏览器 UI → Python HTTP → SQLite，求解、工作流由后端注入。前端可独立编译静态资源。首版用标准库 HTTP 与精确枚举跑通；CP-SAT 对照枚举，LangGraph/向量库不作为启动前置。模型走服务端环境变量，默认关闭付费请求。

| 路由 | 请求 | 成功结果 |
|---|---|---|
| GET /api/status | 无 | {api_version:"1",model_configured:boolean}，configured 表示文本功能已启用、Agent 已接入且字段齐全 |
| GET /api/menu | 无 | {dishes:[Dish]} |
| POST /api/plan | Conditions | Result，执行确定性规划 |
| POST /api/chat | Conditions 加必填 text | Result，使用最近已选 previous_ids，无法确认则追问 |
| POST /api/menu-preview | multipart/form-data，image 单张 JPEG/PNG，最多 5 MiB | {status:"draft",rows:[{name,price_text,unit,spec,window}],warnings:[]}；未知字段 null，人工核验后再由 A 导入 |

Conditions：budget_fen 为1到100000整数，默认2000；canteen 空字符串表示不限；taste 为 all/mild/spicy；goal 为 balanced/strength/activity；prefs 为 noEgg/noMeat/noMushroom 子集；excluded_ids、previous_ids 是菜品ID数组，默认空。text 最长500字。未知的明确排除配料不得入选。
Dish：id 为供餐记录ID；name/canteen/window/category 为字符串；category 为 主食/配菜/蔬菜/套餐；price_fen 正整数固定份价，available 布尔，spicy/meat/egg/mushroom 均可为 null。origin 为 demo/collected，source 为证据引用。供餐列表可含售罄项。
校园 Dish 可附 spice_evidence，level 为 confirmed、reference 或 unknown，value 为布尔值或 null，basis 为原始判断依据列表。spicy 仅承载已确认辣度。taste=mild 接受已确认或参考不辣，排除辣菜及未知辣度。实际辣度可能因档口做法变化，参考信息不能作为过敏或严格忌辣的保证。

Result：status 为 ok/infeasible/needs_clarification/degraded，mode 为 rule/live_model；plans、events、warnings 始终为数组。无解 plans=[]；追问文案写 warnings。每个方案含 ids、title、items（Dish数组）、price_fen、reason、nutrition。营养项 protein/carbs/fiber/fat 为每份克数上下限或 null，method 为 template_demo/recipe_estimate/unknown。前端只渲染实际返回事件 {node,status,detail}，status 为 started/completed/failed/skipped；演示夹具显式标记。无供应商凭据时降级为 rule；图片无法识别返回 503。
知识入口 `POST /api/knowledge` 接收 `{"question":"1 至 500 字"}`，返回 `answer`、`citations`、`sources`、`abstained`、`mode`。
BM25 使用 E 组批准的 9 条教育用片段。`sources` 保留片段 ID、原站链接、适用范围、
来源访问状态和专业审批状态。关闭文本模型时可返回 `retrieval_mode:"bm25_extract"`，
表示直接摘录已复核的摘要。资料不足、菜品成分未知或超出教育范围时返回空引用。
图片使用既有草稿接口。
CP-SAT 的容量由优化模块导出。目前上限为 10000 条候选。返回可附实际 `backend`、`termination` 和候选诊断。Supervisor 只接收明确相关的最小菜单字段（最多 24 道），求解与复核全量在本地执行。
所有失败统一 {error:{code,message}}，错参400、过大413、格式415、依赖不可用503。服务端独立复核可售、同食堂、排除及预算。模型输出不得覆盖权威金额。
模块合同：A 调 B.run(payload, solve, menu)，menu() 返回 Dish[]。A 的 Planning 工具接受 solve(conditions, dishes, *, required_ids=None)，使用 A 保存的菜单。A 显式调用 C.solve(conditions, dishes, recommendation_context=context)，并用 C.validate_plan(ids, conditions, dishes, required_ids=...) 和 A 独立复核。事件由执行节点产生。

### 多轮配餐条件

`POST /api/plan` 和 `POST /api/chat` 都接受以下可选字段。省略对象或子字段时，对应列表为空。

```json
{"recommendation_context":{"recent_plan_ids":[],"required_ids":[]}}
```

- `recent_plan_ids` 最多 20 盘。每盘为一个套餐 ID 或同食堂主食、配菜、蔬菜共 3 个 ID。盘内 ID 不重复，包含旧菜单失效 ID 时跳过整盘。服务器按请求处理这段历史，会话由客户端管理。
- `required_ids` 最多 3 个不重复的当前菜单供餐 ID。每盘必须包含所有明确保留的菜品。`previous_ids` 仍为软偏好，`excluded_ids` 仍为硬排除。
- 字段类型、长度、锁定 ID 或已知历史的餐盘结构无效时返回 HTTP 400 `INVALID_INPUT`。保留与排除、食堂或餐盘槽位冲突时返回 HTTP 200 `needs_clarification`。预算不足、严格配料筛选或组合无解由求解器证明后返回 `infeasible`。超时返回 `degraded`，`termination` 为 `timeout` 或 `feasible_timeout`，后者只保留通过硬约束复核的餐盘。
- 成功解析的 Result 包含 `confirmed_conditions`，字段为 `budget_fen`、`canteen`、`taste`、`goal`、`prefs`、`excluded_ids` 和 `required_ids`。对话工具已接受的新增条件也写入此对象。整组请求条件冲突时为 `null`。自由文本待澄清时保留已确认请求条件。配料参考模式仍以响应顶层 `preference_basis` 标明。
- C 产品策略可回传 `policy:"budget_first_v2"`、`recent_plate_count` 以及已证明的 `max_feasible_price_fen`。保留服务端顺序。旧 TASK-006 直接求解器入口与冻结结果仍用于原实验目标。

## 校园参考模式

服务通过 `--menu-mode campus` 选择校园参考库，`--menu-mode demo` 选择 27 条独立演示数据。省略参数沿用原快照行为。
校园模式下，状态和菜单含 `menu_mode:"campus"`，菜单还含 `school` 和 `notice`。配餐及对话返回同一模式标识和价格、供应提示。
校园菜品 `origin:"collected"`，`review_state` 为 `needs_review`（OCR 整理）或 `verified`（已有人工核验记录），`source_ids` 关联采集来源。价格为整数分，`price_unit` 保存标注计价单位，如“份”“套”或“个”。`meal_slots` 仅表示原记录标注，空数组表示未知。
校园菜品在 HTTP 输出的 `available:null` 和 `supply_status:"unknown"` 表示当前供应未知。推荐资格用 `reference_eligible:true` 表示。后端在 C 的布尔字段接口内映射该资格，返回前按公开字段还原。明确排除条件仍要求配料已知且为 false。

当前校园参考菜匹配营养表时，菜单和餐盘菜品可附加 `nutrition`，包含四项克数区间、参考份量 `reference_serving_g`、`method:"reference_template_estimate"` 及质量标记 `quality`（明确模板 `reference_template` 或粗略模板 `broad_category_fallback`）。餐盘含完整数据时，同一营养项上下限分别相加；餐盘中存在遗漏时保持未知。餐盘质量标记按其中最粗略的参考项确定。配料参考 `ingredient_reference` 含 `meat`、`egg`、`mushroom`，值为 `likely_present`、`likely_absent` 或 `unknown`。

校园模式的 `POST /api/plan` 可显式传入 `preference_basis:"reference"` 表示日常饮食偏好筛选。已确认配料优先。原配料未知时，`likely_absent` 可用于日常偏好，响应带相同的 `preference_basis` 和说明。菜品原有字段保留原值。省略该字段及对话接口沿用严格筛选。严格偏好在相同的其它条件下完全缺少可用配料记录时，无解响应可附 `no_solution_reason:"ingredient_information"`。
