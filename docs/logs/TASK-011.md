# TASK-011 过程记录

日期 / 分支 / 基线提交 / 阶段：

- 2026-12-01
- 2026-12-02 扩展要求补全
- 2026-12-02 审核反馈修正
- `task/TASK-011-responsive-workbench`
- 基线 `main@7e684c9`（已确认 TASK-007 公共协议及 A 组 HTTP 集成入口合并）
- 开发完成，待 PR 审核；未修改 `TASKS.md`、公共协议、后端或其他组文件

目标 / 验收条件：

- 开发响应式配餐工作台、自然语言换菜、营养区间和可展开的真实执行事件。
- 可实际选择食堂、预算、口味、运动目标和排除偏好；完成配餐、换菜预览、差值与事件查看。
- 同字段消费 `/api/status`、`/api/menu`、`/api/plan`、`/api/chat`；明确展示无解、接口失败、规则降级、演示数据、来源和未知营养。
- 桌面、1280px 与 390px 手机视口无横向溢出；断网显示真实状态。

AI 工具与可见模型版本：

- OpenAI Codex，开发会话声明模型为 GPT-5。
- 未创建开发子 Agent；本任务由单一主 Agent 完成。
- 用户建议的 `frontend-design` Skill 在当前会话不可用，未安装或伪造使用记录。本次没有原生加载其他 Skill；实现依据仓库 UI 规范、公共契约和实际浏览器反馈完成。

实际工具与版本：

- Python 3.13.9：标准库 HTTP 测试、本地服务启动、CDP 测试编排。
- Microsoft Edge 158.0.4370.45：真实 Chromium 内核浏览器，经 Chrome DevTools Protocol 驱动。
- `websocket-client` 1.8.0：仅用于可选浏览器验收连接 CDP，不是产品运行时依赖。
- Git 2.56.1：独立分支、提交和 PR；该环境的 Schannel TLS 不可用，克隆公开仓库时以 `http.sslBackend=openssl` 完成。

关键输入与数据版本：

- `AGENTS.md`、`TASKS.md`、`taskpacks/D-FRONTEND.md`、`contracts/API.md`、`contracts/mock.json`、`prompts/AI-DEVELOPMENT-RECORD.md`、`docs/evidence/schema.json`、`services/api/README.md` 已完整读取。
- 实际 `/api/menu` 返回 27 道内置演示菜；`source=内置演示数据`、`origin=demo`。营养返回 `template_demo`，不是真实称量或配方数据。
- 实际 `/api/status` 返回 `model_configured=false`；本次没有产品文本模型调用。`/api/chat` 返回规则提示，前端随后使用同一契约字段调用 `/api/plan`，并明确标注“规则回退”。

方案与实现：

- 使用零构建原生页面，由现有 `python -m services.api.server --web-dir apps/web` 同源托管，避免为答辩现场增加 Node 安装依赖。
- 完成三视图：今日配餐、校园菜单、我的记录；桌面为侧栏加主内容加右侧换菜/事件栏，手机切换为单列与底部导航。
- 配餐条件完整映射 v1：预算分、食堂、口味、目标、偏好、排除与上一餐盘；服务端金额直接展示，不在前端覆盖。
- 换菜优先 POST `/api/chat`。对话不可用时，仅解析明确菜名、类别或“最贵”等规则意图，再用 `/api/plan` 生成替代餐盘；展示替换前后、价格差值、蛋白质区间差值，确认后应用。
- 事件时间线只渲染响应中的 `events`，包括节点、状态、详情；记录本机请求耗时和端点，但不补造未发生的节点。
- 未知配料、辣度、含肉信息和营养显示“未知”；演示数据有独立标签；来源在折叠详情中可查看。
- 断网或接口失败时显示真实错误与原餐盘不可用状态；不自动载入 Mock 冒充求解结果。
- “记入今天”只保存到浏览器 `localStorage`，界面明确标注“本机保存 · 未同步服务端”。

## 2026-12-02 扩展要求补全

- 完整读取附件 `D-FRONTEND(1).md`，并复核 `prototype/校园营养搭子-V3.html` 的餐盘、换菜、来源、未知营养和本地记录交互。
- 新增 `apps/web/api-adapter.js`，统一封装 `/api/status`、`/api/menu`、`/api/plan`、`/api/chat`、`/api/menu-preview` 与 Mock 夹具；页面默认 HTTP，可切换 Mock 或在 URL 使用 `?mode=mock`。
- 新增 `apps/web/mock-contract.json`，内容与 `contracts/mock.json` 完全一致；测试逐对象比较，防止演示字段漂移。Mock 模式持续显示紫色状态条，不调用真实配餐接口。
- 新增今日概览：真实展示当前菜单数量、食堂数、供应确认数、本机记录数、来源构成、未知配料字段和当前餐盘。
- 校园菜单新增图片识别草稿：支持 JPEG/PNG、5 MiB 限制、HTTP multipart 调用、503 真实失败、Mock 草稿、未知字段和“未导入”提示。
- 新增决策实验室：展示最近请求适配器、端点、耗时、时间、响应状态、真实事件、候选数量、独立校验和排序目标；不展示隐藏推理。
- AI 换菜线程支持连续操作，每次请求继续携带最近餐盘 ID。真实文本模型成功分支仍依赖 B 组交付；未将规则回退冒充模型调用。
- 浏览器脚本实际执行搜索、食堂和类别筛选；连续完成两轮规则换菜，确认对话线程与当前餐盘上下文持续更新。
- 使用浏览器内显式测试替身验证 `mode=live_model` 成功返回、方案预览和测试事件展示；测试事件名带 `test_double`，不计作真实模型调用。
- 增加可访问名称审计（未命名按钮 0、未关联字段 0）和 `prefers-reduced-motion` 计算样式验证。
- 技术栈保留原生 HTML/CSS/ES Modules：附件将 React/Vite 描述为“优先”，当前环境没有 Node 且后端支持直接托管静态目录；已通过模块化适配器、设计系统和真实浏览器测试保障可维护性。

新增或修改文件：

- `apps/web/index.html`
- `apps/web/styles.css`
- `apps/web/app.js`
- `apps/web/api-adapter.js`
- `apps/web/mock-contract.json`
- `apps/web/README.md`
- `tests/frontend/test_frontend_contract.py`
- `tests/frontend/e2e_cdp.py`
- `tests/frontend/README.md`
- `tests/frontend/evidence/*.png`
- `docs/evidence/D/TASK-011.jsonl`
- `docs/logs/TASK-011.md`

失败、定位、修正与重试：

1. 系统 Edge 初始无头截屏遭本机 GPU 进程崩溃。改用 Swiftshader、关闭 GPU 沙箱后恢复；后续使用 CDP 精确设置视口。
2. 以系统窗口 `390px` 直接截屏时被 Edge 最小窗口宽度 504px 裁切。通过 `Emulation.setDeviceMetricsOverride` 实测 `innerWidth=390`、`scrollWidth=390`，确认并非页面溢出，并将该方式固定到测试。
3. 菜单筛选的 `.sr-only` 标签继承 `.field > span` 的 `width:100%`，使 1440px 文档滚动宽度达到 2262px。增加专用 `.field > .sr-only` 覆盖后，桌面、1280px 和 390px 断言均无横向溢出。
4. 首次 CDP 换菜测试传入未执行的箭头函数表达式，预览没有触发；修正为 IIFE 后完成真实 `/api/chat` 降级和 `/api/plan` 预览。
5. 初次记录页截图在 `view-in` 动画完成前采集，出现半透明伪故障；浏览器脚本等待动画后重新取证，页面代码无需修改。

验证命令 / 实际结果：

```powershell
python -m unittest tests.frontend.test_frontend_contract -v
```

- 2026-12-02 00:22 +08:00 扩展后实跑：7 项通过，0 失败，0 跳过。新增 Mock 与公共合同一致性、适配器资源、首页、图片草稿和决策实验室检查。

```powershell
python tests/frontend/e2e_cdp.py
```

- 2026-12-02 00:41 +08:00 扩展后实跑：`TASK-011 CDP browser smoke passed`。
- 覆盖真实 Edge 首页摘要、`¥0.01` 无解、力量目标/`¥25` 配餐、自然语言“换掉配菜，想试试鱼”、连续第二轮蔬菜换菜、筛选、规则回退、价格/蛋白质差值、应用、本机记录、HTTP 图片识别 503、Mock 未知营养、Mock 草稿、决策实验室、真实模型成功返回测试替身、可访问名称、减少动效、1440/1280/390 宽度、断网错误和无未捕获异常。
- 截图位于 `tests/frontend/evidence/`；结构化记录见 `docs/evidence/D/TASK-011.jsonl`。

```powershell
git diff --check
```

- 实跑通过，无空白错误。

```powershell
python -m unittest discover -s tests/backend -v
```

- 2026-12-02 00:22 +08:00 只读回归：26 项通过，0 失败，0 跳过；确认新增静态前端未破坏既有服务与同源资源测试。

```powershell
python -c "import json,jsonschema,pathlib; ..."
```

- 按 `docs/evidence/schema.json` 校验 `docs/evidence/D/TASK-011.jsonl`：补全记录后全部通过。

## 2026-12-02 审核反馈修正

- 将 TASK-011 的 21 条历史正式开发证据从 `tests/frontend/evidence/` 迁移到 `docs/evidence/D/TASK-011.jsonl`，并追加本次迁移记录，共 22 条。
- 原有 15 张截图继续保留在 `tests/frontend/evidence/`；全部证据引用继续指向原截图文件。
- 修正浏览器工具事件中指向证据目录而非具体文件的引用，改为 `desktop-02-workbench.png`。
- 在仓库根目录执行 `python scripts/validate_evidence.py`，全局校验通过，共读取 59 条事件；其中包含 D 组 TASK-011 的 22 条正式记录。
- 本次仅迁移正式证据并更新路径，不重写页面。原生 HTML/CSS/ES Modules 方案已通过第一阶段审核并继续保留。
- 下一阶段保持现有页面，与 B 组真实 Agent、C 组算法和 E 组真实数据进行最终联调，并继续改善视觉、交互、真实状态和答辩演示。

## 2026-12-02 第二阶段：体验与 AI 可视化

- 基线：已合并 `main@fd39771`；分支 `task/TASK-011-phase2-experience`。未重构框架，继续使用原生 HTML/CSS/ES Modules。
- 品牌与首页调整为浙江工业大学校园场景；食堂名称仍完全来自接口，不在前端写死养贤府、家和堂或菜品数据。
- 菜单支持可选 `floor`/`canteen_floor`/`floor_name`/`level`/`window_floor` 字段，并从真实 `window` 的“一楼/…”等前缀解析楼层；无楼层时自动隐藏楼层筛选。
- 千条菜单采用单次 HTTP 快照、前端过滤和每批 40 条按需渲染；支持菜名、价格、档口与楼层搜索，以及食堂、楼层、类别组合筛选。
- 自然语言请求新增请求前条件摘要，识别预算、食堂、口味、运动目标、蛋/肉/菌菇限制和指定保留菜品；摘要明确标识为前端提炼，最终以服务端结果为准。
- 未配置模型时，仍会先请求 `/api/chat`，随后明确回退 `/api/plan`；没有当前餐盘时也可通过自然语言直接生成规则方案。无解、冲突、等待和失败重试均有独立状态。
- 决策实验室增加七阶段实际流程视图。Supervisor、Planning、CP-SAT/求解、校验、Review 事件按服务端返回值展示，缺失节点显示“未返回”；支持可选 citations 知识引用，不展示隐藏推理。
- 当前本机没有 OR-Tools，C 组模块通过 HTTP 接入后真实事件按实际响应显示 `optimizer/cp_sat` 跳过或 `solve`、`validate` 完成，没有把枚举回退标成 CP-SAT 成功。GitHub CI 的 CP-SAT 作业已通过。
- B 组 DeepSeek 尚未配置，真实模型调用保持未测；成功返回分支继续使用显式 `test_double_agent` 测试替身验证，不计作真实模型调用。
- 已启动 `--menu-mode campus` 联调 A 组正式校园参考库：1197 条采集菜，养贤府 767 条、家和堂 430 条；全部为 OCR 整理 `needs_review`，实际供应和营养保持未知。前端没有写入虚构校园菜品。
- 第二阶段截图使用 `phase2-` 前缀，第一阶段截图保留为优化前证据，共新增 22 张。

第二阶段验证：

```powershell
python -m unittest tests.frontend.test_frontend_contract -v
```

- 7 项通过。

```powershell
python -m unittest discover -s tests/backend -v
```

- 31 项通过。

```powershell
python -m unittest discover -s tests/agents -v
python -m unittest discover -s tests/optimization -v
```

- B Agent：22 项通过。
- C 优化：42 项通过，4 项因本机未安装可选 OR-Tools 跳过。

```powershell
python tests/frontend/e2e_cdp.py
```

- `TASK-011 CDP browser smoke passed`。
- 覆盖 1440/1280/390 视口、自然语言配餐、保留菜品、连续换菜、冲突提示、请求等待与失败重试、真实 1197 条校园菜单的菜名/价格/食堂/楼层/类别筛选、分批渲染、A/C 事件流水线、B 成功形状测试替身、RAG 引用占位展示、Mock/断网和无未捕获异常。

```powershell
python scripts/validate_evidence.py
```

- 第二阶段最终校验通过：全局 150 条事件，其中 D 组 TASK-011 为 32 条。

### 2026-12-03 用户复测修正

- 候选餐盘标签现在直接展示参考总价；当三个候选价格完全相同时，页面提示“预算内不同价位组合的排序仍由求解器决定”，不修改 C 组排序实现。
- 无解状态增加前端原因诊断。按当前真实校园菜单、食堂、预算和排除条件分别统计参考菜、预算内菜品、明确符合与标签未知数量。
- 选择“不吃肉”或“不吃蛋”时，页面明确显示配料标签不足、0 道明确符合、未知数量，并隐藏“提高预算”按钮，改为“清除饮食限制并重试”和“查看菜单来源”。
- 低预算、未知辣度、食堂无适用菜和缺少餐盘类别分别给出对应原因与可执行操作，原始服务端警告折叠保留。
- 真实校园联调已验证：家和堂 ¥30 选择“不吃肉”时 425 道参考菜全部肉标签未知；选择“不吃蛋”同样不能形成安全餐盘。截图：`tests/frontend/evidence/phase2-desktop-16-ingredient-no-solution.png`。
- 本次不修改 C 组候选排序，也不给 E 组 1197 条菜补写肉蛋标签；两项仍分别由 C/E 完成。

后续联调需求：

- A 组：当前已联调 `menu_mode/school/notice/price_unit/review_state/source_ids/reference_eligible` 与 `available:null`；后续可在 Dish 增加显式 `floor` 以减少从档口名称解析楼层的依赖。
- B 组：通过现有 `/api/chat` 返回实际 Supervisor/Planning/Review 事件和 `mode=live_model`；前端已兼容，无需新路由。
- C 组：安装启用 OR-Tools 后沿用现有 optimizer 注入；前端已将 `cp_sat`、`solve`、`validate` 映射到决策流程。
- E 组：真实菜单导入后可继续附带 `review_state` 和可选每菜 `nutrition`；缺少时显示待核验/营养未知。

第二阶段 PR：

- PR [#14](https://github.com/hiur2233/NutriCampus/pull/14)，分支 `task/TASK-011-phase2-experience`，目标 `main`。
- Head 提交 `947d2c2`。
- GitHub Actions 的 Windows、Ubuntu、CP-SAT、campus-reference 和 demo-screenshot 五项检查全部通过。
- 当前 D 组正式证据共 32 条，全局校验 150 条。

未测项：

- 未验证 B 组真实智能体、DeepSeek/其他文本模型和 `/api/chat` 成功返回方案的分支，因为当前状态为 `model_configured=false`。
- 未验证 E 组真实采集菜单、真实营养称量或图片 OCR；本次菜单均为演示数据。
- 未在 Firefox、Safari 或真实移动设备上实跑；仅验证 Edge 1440/1280/390 模拟视口。
- 未执行屏幕阅读器人工验收和真实低带宽/慢响应测试。

人工提供、审核或核验：

- 用户提供了仓库、TASK-011 目标、必读文件和“直接开发、真实接口优先、完成 PR”的授权。
- 尚无项目成员对最终页面、截图或 PR 的人工视觉审核与验收结论。

待确认事项 / PR：

- PR [#10](https://github.com/hiur2233/NutriCampus/pull/10) 已创建，目标分支 `main`，当前等待审核。
- 2026-12-02 扩展提交 `718c6eb`、证据回填 `56f5a92` 已推送到 PR #10；GitHub Actions Windows 与 Ubuntu 检查均通过，当前等待人工审核。
- 公共合同无需变更；联调 B 组真实对话、E 组采集数据后需重新执行浏览器 smoke。

## 2026-12-03 最终多轮状态收尾

- 基线：PR #20 已合并，从 `origin/main@0e2bf9e` 新建独立分支 `task/TASK-011-dialogue-state`；继续保持原生 HTML/CSS/ES Modules，不重构页面。
- 自然语言请求改用独立条件快照，预览阶段不提前覆盖表单。成功应用 `/api/chat` 或回退 `/api/plan` 餐盘后，再同步预算、食堂、口味、运动目标、饮食限制和排除项。
- 优先读取 A 组可选的 `confirmed_conditions`；当前接口没有该字段时，只使用本次实际提交且经服务端外层校验的条件，不根据自然语言或模型文本猜测已确认结果。
- 应用推荐餐盘、切换候选和应用换菜后更新 `previous_ids`；本轮换菜目标和历史排除项合并发送，应用后把实际移除菜品加入 `excluded_ids`。
- 主动提交条件表单生成新餐盘时清空历史；重试、放宽预算、清除偏好保留历史；新增“新会话”按钮清空餐盘、候选、事件、预览、保留与排除历史，但保留表单条件。
- 使用请求序号防止已取消的旧请求在“新会话”后重新写入餐盘或预览；浏览器测试包含延迟响应期间点击新会话的竞态检查。
- 对 `status=degraded` 且仍有方案的响应增加“时限内可行方案”提示，明确已独立校验但未完成全部最优性证明。
- 知识问答浏览器检查通过真实 `/api/knowledge` 调用离线 BM25，显示 `KB-DIET-001`、原文来源和 HTTPS 证书警告说明；live 保持关闭，没有付费模型请求。

最终验证：

```powershell
python -m py_compile tests/frontend/e2e_cdp.py tests/frontend/test_frontend_contract.py
python -m unittest tests.frontend.test_frontend_contract -v
python -m unittest discover -s tests/agents -v
python -m unittest discover -s tests/backend -v
python tests/frontend/e2e_cdp.py
```

- 前端合同：7 项通过。
- B 组 Agent/对话：40 项通过。
- 后端：34 项通过。
- 浏览器：`TASK-011 CDP browser smoke passed`；真实 campus 菜单、显式模型替身两轮换菜、知识问答、超时可行餐盘、新会话和 1440/390 视口均通过。
- 浏览器测试使用 `dialogue-final-` 新前缀生成 21 张截图；旧的 `desktop-*` 与 `phase2-*` 截图未被覆盖。
- 额外执行 C 组优化回归：89 项中 73 项通过、2 项失败、14 项跳过。失败为测试固定期望值不匹配当前 E 组快照哈希，以及本机未安装 OR-Tools 时仍要求真实 `cp_sat:` 事件；均不属于 D 组前端改动，已在 PR 中如实说明。
- 未调用 DeepSeek 或其他付费模型，未记录 `model_call` 成功事件。

联调边界：

- 前端已兼容可选 `result.confirmed_conditions`。若后续需要让用户区分“前端请求条件”“模型已确认条件”和“模型澄清后的条件”，建议 A 组在 `/api/chat` 成功响应中增加该字段；当前不凭前端猜测补造。
- `previous_ids` 和 `excluded_ids` 已通过两轮浏览器替身和真实后端请求体检查；B 组真实模型仍需在启用 DeepSeek 后复测实际语义。

## 2026-12-04 推荐历史与最终前端冻结

- 基线：同步 PR #26 合并后的 `origin/main@27189ed`；PR #21、#22、#24、#26 均已合并。新分支为 `task/TASK-011-recommendation-context`。
- `/api/plan` 与 `/api/chat` 现在统一携带 `recommendation_context.recent_plan_ids` 与 `required_ids`。历史只记录当前有效请求成功展示的完整餐盘，最多 20 盘；以菜单内容指纹、预算、食堂、口味、目标、忌口、排除、锁定和配料参考模式隔离。
- 自然语言明确“保留”与餐盘行“锁定”进入 `required_ids`；`previous_ids` 保持为当前或上一轮餐盘软提示，不会自动变成硬保留。再次点击可取消锁定。
- 成功结果优先使用 A 组 `confirmed_conditions`；该字段显式为 `null` 时只更新实际展示产生的前轮餐盘，不修改已确认条件。服务端需要澄清时保留原状态。
- 候选顺序完全采用 C 组返回顺序，并在页面标明“近预算搭配 / 省钱搭配”。实际总价、营养估算、配料参考/严格忌口、无解、degraded 可行盘和菜单来源继续按真实响应展示。
- 会话重置清空推荐历史、`previous_ids`、`excluded_ids`、`required_ids`、当前盘和预览，同时保留表单中的预算、食堂、口味、目标和忌口。条件变化和迟到响应均有独立失效机制。

真实浏览器五轮结果（家和堂、30 元、无忌口、口味不限，`backend=cp_sat`）：

| 轮次 | 首推菜名组合 |
|---|---|
| 1 | 小馆招牌炸酱面 · 香干瘦肉 · 回锅土豆 |
| 2 | 南昌拌粉 · 笋干肉丝 · 海带丝 |
| 3 | 小馆麻辣拌面 · 黄豆鸡脚 · 有机花菜 |
| 4 | 鸡蛋炒饭 · 鱼香肉丝 · 油焖茭白 |
| 5 | 手工杂酱豌豆尖西红柿米线 · 萝卜羊肉 · 蒸南瓜 |

- 上述顺序按页面返回菜名排列；5 次首推菜名组合均不同，且每轮候选均保留服务端顺序。
- 锁定 `FOOD-20261202-0513` 后连续生成，所有返回方案均包含该 ID；取消锁定后 `required_ids` 为空，再锁定后恢复。
- AI 换菜测试使用显式模型替身：请求继承 30 元、家和堂和锁定 ID；应用后下一真实 `/api/plan` 请求继续携带已确认预算、食堂、排除项、`previous_ids` 和锁定 ID。
- 8 次每轮 3 盘的边界测试中，随后请求历史最终固定为 20 盘；预算变化立即清空历史；迟到的旧响应对新会话无写回。

最终验证：

```powershell
$env:PYTHONPATH='C:\Users\C1970\Documents\Codex\.deps\ortools-only'
python -m unittest tests.frontend.test_frontend_contract -v
python -m unittest discover -s tests/agents -v
python -m unittest discover -s tests/backend -v
python -m unittest tests.optimization.test_http_recommendation_context -v
python tests/frontend/e2e_cdp.py
```

- 前端合同 7/7、Agent 40/40、后端 35/35、推荐上下文 HTTP 5/5。
- 浏览器：`TASK-011 CDP browser smoke passed`；29 张 `recommendation-final-*` 截图与 `recommendation-context-results.json`。
- 本地完整 C 优化回归 115 项：113 通过、1 跳过、1 项 Windows 工作树 CRLF 导致的固定 CSV 哈希不匹配；真实 CP-SAT 浏览器五轮及推荐专项全部通过。
- 本轮实际使用 OR-Tools 9.15.6755；未调用 DeepSeek 或其他付费模型。
- 独立 PR [#28](https://github.com/hiur2233/NutriCampus/pull/28) 的首轮 GitHub Actions 六项全部成功：backend Ubuntu/Windows、cp-sat Ubuntu/Windows、campus-reference、demo-screenshot；PR 当时为 `mergeable_state=clean`。

剩余联调：

- B 组真实 DeepSeek 成功语义仍需在授权额度下复测；本轮模型成功分支使用明确标记的替身。
- 真实食堂供应、OCR 分类和营养仍为参考数据状态，不因推荐轮换而升级为人工核验事实。

## 2026-12-05 Review 降级餐盘修复

- 基线：PR #34 已合并，`origin/main@e108545`；分支 `task/TASK-011-review-fallback`。本轮只修改 D 组前端、浏览器测试和证据。
- `/api/chat` 返回 `status=degraded` 且 `plans` 非空时，现在与 `status=ok` 一样进入可用餐盘路径。Review 失败不再落入追问或规则 `/api/plan` 覆盖分支。
- 降级换菜预览可在服务端返回的多个已校验餐盘中切换；应用后仍显示所选候选索引，并继承 `confirmed_conditions` 中的预算、食堂、锁定和排除条件。
- Review 解释失败与分析器超时分开显示：Review 事件失败显示“Review 解释降级”，`termination=feasible_timeout` 才显示“时限内可行方案”；页面不把解释失败宣传成完整 AI 成功。
- 服务端真实 `warnings` 和执行事件继续原样展示。`degraded` 空餐盘、`infeasible`、`needs_clarification` 分别保留自身状态。

真实浏览器结果：

| 同名南昌拌粉 ID | Review 降级结果 | 应用选择 | 下一轮继承 |
|---|---|---|---|
| `FOOD-20261202-0012` | `degraded/rule`，`backend=cp_sat`，3 盘，价格 25/25/10 元 | 第 2 盘：南昌拌粉 · 生炒鸡 · 炒素菜 | 25 元、锁定 0012、累计排除、`previous_ids` 和 3 盘近期历史 |
| `FOOD-20261202-0367` | `degraded/rule`，`backend=cp_sat`，3 盘，价格 25/25/13 元 | 第 2 盘：南昌拌粉 · 葱爆羊肉 · 拌笋丝 | 25 元、锁定 0367、累计排除、`previous_ids` 和 3 盘近期历史 |

- 两轮降级预览均显示 Review 失败事件、服务端 warning 和候选切换按钮；应用前后 `/api/plan` 请求计数不变，确认没有额外请求覆盖原结果。
- 额外覆盖 `degraded` 空餐盘、`needs_clarification`、`infeasible`、`feasible_timeout` 非空三盘与 `timeout` 空餐盘。
- 完整浏览器命令：`python tests/frontend/e2e_cdp.py`；输出 `TASK-011 CDP browser smoke passed`、42 张 `review-fallback-final-*` 截图及 `joint-campus-results.json`。
- 前端合同 7/7、Agent 46/46、A/C 推荐上下文 HTTP 5/5；后端完整套件本轮出现一次计时敏感用例失败，单独复跑该用例通过。
- 使用 OR-Tools 9.15.6755 和显式模型替身，付费模型请求为 0。

剩余问题：

- 真实 DeepSeek 的 Review 失败文本与延迟仍需在授权额度下复测；前端状态机与事件分类已按真实 HTTP 形状完成。
- 真实食堂供应、OCR 和营养仍按参考数据状态展示。
