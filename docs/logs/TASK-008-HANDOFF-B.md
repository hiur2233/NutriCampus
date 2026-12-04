# B 组 · Planning 工具传递明确保留条件

对话使用 `POST /api/chat` 的原条件，并可附带 `recommendation_context.required_ids`。Supervisor 和 Planning 只把用户确实确认要保留的菜品交给 A。按当前餐盘找到供餐 ID；同名档口不能唯一确定时追问。保持 `previous_ids` 为软偏好。

```python
solved = solve(effective_conditions, dishes, required_ids=explicit_keep_ids)
```

每轮最多 3 个已确认锁定 ID。A 将此列表与请求已有锁合并，保留原预算、食堂、忌口、口味和排除约束。A 已接现有 `parse_explicit` 的明确保留结果。B 改用带关键词的工具调用时保持其含义，或按实际使用的 A 包装入口对接。模型猜测不能成为锁。

以 `confirmed_conditions` 交付实际生效的字段。若工具回传 `needs_clarification`，把冲突反馈给用户。若回传 `degraded`，保留真实的超时状态和 A 核过的可行盘。A 只向 Supervisor 提供有界菜单摘要和明确锁定 ID，近期历史留在求解器。

验收用真实家和堂菜单和模型替身。在当前餐盘里选中任一同名南昌拌粉，要求保留拌粉并换掉煎蛋（`FOOD-20261202-0001`），总价不超过 30 元。回执需包含准确拌粉 ID 与煎蛋排除 ID，且每个餐盘符合两项约束。
