# 前端工作区

TASK-011 提供无需构建步骤的原生 HTML/CSS/ES Modules 工作台。`api-adapter.js` 统一封装同源 HTTP 与 `contracts/mock.json` 对应的前端 Mock 夹具，页面包含今日概览、响应式配餐、自然语言配餐与连续换菜、菜单识别草稿、营养区间、来源、无解/失败/降级状态、决策实验室和本机餐盘记录。

从仓库根目录启动：

```powershell
python -m services.api.server --port 8000 --web-dir apps/web
```

浏览器打开 `http://127.0.0.1:8000/`。文本模型未配置时，对话接口返回规则提示，前端会明确标注并回退到 `/api/plan` 进行换菜预览；不会伪造模型节点或事件。

默认使用真实 HTTP。侧栏“切换 Mock”或 URL `?mode=mock` 可进入合同夹具模式；该模式在页面顶部持续标记，不调用产品 API，并使用合同中的未知营养、识别草稿和示例事件验证界面。`apps/web/mock-contract.json` 由测试保证与公共 `contracts/mock.json` 完全一致。

校园菜单页的图片草稿调用 `/api/menu-preview`。服务端未配置视觉能力时会显示真实 503；草稿不会自动导入菜单。决策实验室只展示最近一次请求中实际返回的状态、事件、候选数量和独立校验事实。

## 校园模式与业务冻结

- 已适配 A 组 `--menu-mode campus` 的浙江工业大学校园参考响应：读取 `menu_mode`、`school`、`notice`、`price_unit`、`review_state`、`source_ids` 和 `reference_eligible`；食堂不写死，养贤府、家和堂或其他食堂自动生成筛选。
- 支持可选楼层字段 `floor`、`canteen_floor`、`floor_name`、`level`、`window_floor`；旧 v1 数据没有楼层时隐藏楼层筛选。
- 菜单首次只渲染 40 条，支持“继续显示”、菜名/价格/档口搜索、食堂/楼层/类别筛选，避免千条菜单一次性写入 DOM。
- 自然语言请求会先显示前端提炼的条件摘要，再发送现有 `/api/chat`。模型未启用时明确回退 `/api/plan`；没有当前餐盘时也可直接生成规则方案。
- 决策实验室把实际返回的 Supervisor、Planning、CP-SAT/求解、校验、Review 事件映射到七阶段视图；缺失节点显示“未返回”，不使用占位成功状态。
- 工作台已接入 DeepSeek、CP-SAT、校园菜单和 BM25。Review 降级时可应用已校验餐盘，页面标识参考辣度及证据。冻结版截图和操作见 [交付索引](../../reports/delivery/INDEX.md)。
- 校园响应当前从档口名称中的“一楼/二楼”等前缀解析楼层；若后续 Dish 增加显式 `floor`，前端会优先使用。其余字段继续使用 v1 `Dish`，不要求前端写死学校数据。

测试见 [tests/frontend](../../tests/frontend/README.md)。设计依据见 [UI_DESIGN.md](../../docs/archive/phase0/docs/UI_DESIGN.md)。
