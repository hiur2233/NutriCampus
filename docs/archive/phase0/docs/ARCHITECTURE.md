# 初步系统与Agent架构
此文件是筹备设计草案；正式接口/数据库/页面设计须Phase 0批准后冻结。

## 系统边界
React UI通过FastAPI访问领域服务。业务数据库管理菜单、版本、记录和偏好；知识索引存引用段落。后端模型适配器封装供应商，服务端优化器与校验器独立运行。上传文件存受控目录，数据库存证据引用。外部模型只接收当前任务必需的脱敏数据。

```mermaid
flowchart TD
  U["用户输入"] --> I["意图解析与澄清"]
  I --> G{"条件完整且允许？"}
  G -->|否| C["追问或说明限制"]
  G -->|是| P["规划工作流"]
  P --> M["菜单与约束求解"]
  P --> K["知识检索"]
  M --> V["独立校验"]
  K --> V
  V -->|通过| O["结果与引用"]
  V -->|失败| F["有限修复或规则回退"]
  F --> V
```

图中的检索、求解和校验是工具/节点；不是“七个智能体已实现”。

## 职责分类
| 原提议 | 初期实现 | 成为独立Agent的条件 |
|---|---|---|
| Supervisor | 确定性路由/状态机 | 需要模型自主选择子任务，且实验证明收益 |
| Vision | 一次多模态结构化调用＋人工核验节点 | 需要自主裁切/重查等多步工具闭环 |
| Nutrition | 单位换算/配方累加/区间计算函数 | 通常不需要Agent，数值交给代码 |
| Planning | 可选真正Agent：调用菜单/求解/检索，观察结果并决定追问或停止 | 有真实工具循环、独立上下文、调用轨迹 |
| Knowledge | 初期检索工具，P1独立检索Agent | 自主查询改写/检索重试/证据选择 |
| Safety | 必须规则校验＋可选LLM语义审核节点 | 不因为用了LLM就叫独立Agent |
| Report | 数据聚合与模板，必要时单次总结模型 | 自主多步分析需求成立才升级 |

更稳妥的初期路径是固定工作流完成闭环，再给Planning有限工具自主权。课程展示如采用固定工作流，应称“知识增强约束工作流”；多Agent仅指后续真实独立Planning/Knowledge循环。

## 共享状态与协议
State字段（版本v1）：request_id、session_id、user_id匿名引用、input_text、locale、constraint_draft、confirmed_constraints、menu_snapshot_id、profile_version、candidate_ids、solver_result、evidence、safety_flags、errors、cost_usage、events、final_result、status。
只允许节点写自己负责字段；约束修改须记录diff；菜单快照不可在同一求解中漂移。持久化会话不包含模型隐藏推理。

约束草案示意（协议示例，无真实用户数据）：
```json
{
  "schema_version": "1",
  "budget_fen": 2000,
  "canteen_ids": [],
  "excluded_ingredient_ids": [],
  "taste": "mild",
  "meal_slot": null,
  "locked_dish_ids": [],
  "uncertain_fields": ["canteen_ids"],
  "needs_clarification": true
}
```
单位、空值语义及字段枚举由后端schema约束；不能把“二食堂”直接当数据库ID，需名称解析。修改状态使用显式set/add/remove操作，解决“现在可以吃鸡蛋”的偏好恢复。

工具合同：
| 工具 | 输入 | 输出/约束 |
|---|---|---|
| search_menu | snapshot、食堂、餐次、filters | dish_id、价格分、availability、provenance；只读 |
| solve_plan | confirmed_constraints、snapshot、锁定项、目标权重 | status、plan_ids、objective、gap/bound（可用时）、elapsed |
| compute_nutrition | dish/recipe版本、份量 | 营养区间、依据、缺失项；禁止凭空补齐 |
| retrieve_evidence | query、适用人群、知识版本、top_k | chunk_id、片段、来源URL、发布日期 |
| validate_plan | 原始确认约束＋方案＋权威快照 | pass、violations、warnings；独立于生成器 |
| record_meal | 用户确认后的plan快照、实际份量、idempotency_key | record_id；写入需明确记录动作 |
| emit_event | node、status、摘要、elapsed、usage | append-only事件，不接收伪造“成功” |

最终结果：status(ok/needs_clarification/infeasible/degraded/error)、mode(rule/live_model/replay)、plans、total_price_fen、nutrition_estimates、citations、constraint_checks、warnings、trace_id。
一次成功HTTP响应不等于模型真调用；后端记录provider/model/request_id（供应商支持时）及usage。无法提供供应商ID时记录自有trace并明确该字段缺失，不能虚构。

## 优化模型草案
候选菜i、餐次t；x_it∈{0,1}，份量初期固定，避免伪精确半份。可售a_it、价格p_i单位分；预算B_t。
硬约束：x_it≤a_it；Σp_i x_it≤B_t；排除或成分未知且不能满足明确限制的菜x_it=0。指定食堂只留其菜；若允许所有食堂，用y_ct选择一个食堂并约束x_it≤y_c，Σy_ct=1。类别约束首期为单套餐或主食/配菜/蔬菜组合，适用范围明确；不能将所有校园饮食都强制三菜。
过敏原不明不得宣称过敏安全，也不自动给特殊医疗饮食推荐。

软目标最小化：
J = w1×营养目标区间偏离 + w2×费用归一项 + w3×重复惩罚 + w4×与旧餐盘差异 + w5×偏好不匹配。
目标区间没有可靠来源/用户确认时，营养偏离项关闭，改为一般食物类别多样性；不能使用原型模板作为医学目标。
同单位后归一化至0–1，权重只在开发集调参；硬约束不能通过低权重被违反。先求可行再优化，不将软目标混作安全边界。
营养不确定区间[L_i,U_i]可做敏感性分析；如采用保守营养上下限需明确仅对可靠估算适用，否则容易无解。
以ε约束或逐次排除同解生成低价/偏好多样/最少换菜三方案；名称必须与目标实际一致。无解列出冲突条件及可选放宽项，不默默提高预算/取消排除。
CP-SAT返回FEASIBLE不能宣称全局最优，UNKNOWN不等于INFEASIBLE；分别展示求解上限、已找到解、gap或未获证明。[S05]

## 调度、重试及安全
每请求暂定最多6次工具调用、2轮纠错、总60秒；普通模型调用30秒超时，网络429/5xx退避重试最多2次并尊重Retry-After，受总限时和预算限制；401不盲目重试。
无解→解释/追问；schema错误→一次有错误详情的修复→规则回退；检索无证据→仅展示菜单事实/说明知识不足；视觉不确定→人工核验；状态过期→重新获取并提示。
强制独立校验位于所有路径末尾。任何Agent都没有任意SQL、shell、网络URL抓取、发消息或支付权限；工具参数必须在白名单内。
用户发新条件取消旧运行，旧request_id结果不覆盖新状态。record_meal及导入发布使用幂等键；模型重试不能重复写记录。
事件用SSE候选方案：sequence、request_id、node、started/completed/failed、输入摘要、工具结果摘要、耗时、tokens、校验状态。显示可审计摘要，不显示/编造隐藏思维链。

## 记忆
会话短期保留本轮条件和最近确认状态；长期只存用户明确保存的偏好/记录；支持查看、编辑、删除。售罄属于供应快照，不能作为永久个人偏好。未来多用户必须按user_id隔离读写与检索，不能依赖提示词隔离。

## 开发Agent与产品Agent的区别
本轮主助手承担分析角色，未启动独立子Agent；“产品经理/工程师/测试员”是职责，不是本轮运行数量。
未来可在获准开发后使用独立子Agent处理数据核验、前端实现、后端实现和独立评审。任务必须有文件范围、输入、产物、验收、真实agent_id、开始结束时间和工具日志。共享目录避免同时改同文件，主Agent检查diff与测试后合并；不能仅凭子Agent说完成就验收。

