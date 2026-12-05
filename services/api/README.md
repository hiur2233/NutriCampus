# 本地 HTTP 服务

从仓库根目录运行 `python -m services.api.server --port 8000`。基础服务、SQLite、测试和证据命令使用 Python 3.11+ 标准库，无需执行 pip install。
浏览器可访问 http://127.0.0.1:8000/api/status 和 http://127.0.0.1:8000/api/menu。

PowerShell 配餐示例：

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/plan -Method Post -ContentType application/json -Body '{"budget_fen":2000,"goal":"strength","taste":"mild","prefs":["noEgg"]}'
```

协议见 [公共 API](../../contracts/API.md)。服务绑定本机。将 `.env.example` 复制为 `.env` 可设置端口、数据库与接入模块，已有环境变量优先。也可用 `--env-file` 指定配置。D 组可通过开发服务器同源代理转发 `/api`，或执行 `python -m services.api.server --web-dir apps/web/dist` 同时提供已构建的前端。

| 接入 | 设置或交付物 | 行为 |
|---|---|---|
| B 智能体 | `NUTRICAMPUS_AGENT_MODULE` 填实际 Python 模块路径，提供 `run(payload, solve, menu)` | `solve(payload, dishes)` 由 A 注入，使用同一菜单快照。失败时返回降级提示，保留用户确认的条件 |
| B 图片识别 | 同一模块可提供 `preview(image_bytes, content_type)` | 接收 JPEG/PNG，输出协议中的草稿。只有审过的 CSV 才进入菜单导入流程 |
| C 优化 | `NUTRICAMPUS_OPTIMIZER_MODULE` 填实际 Python 模块路径，提供 `solve(payload, dishes)` 和 `validate_plan(ids, payload, dishes)` | 两个函数齐备后启用。A 按 SQLite 菜单复核供应、条件、金额。异常时回退本地枚举 |
| D 前端 | 同源代理或 `--web-dir` 指向含 index.html 的构建目录 | 沿用 `/api/...` |
| E 数据和模型 | 校验后的单餐 CSV，模型连通性与预算由 E 确认 | 服务器凭据留在本地。经授权后设置 `NUTRICAMPUS_ENABLE_LIVE=1`，配齐文本或视觉所需项 |

可选模块的依赖由提供组随模块交付。默认配置支持状态、菜单和配餐。聊天提示用户回到表单确认条件，图片预览返回 503。状态接口表示文本功能已启用且配置齐全。供应商实际可用性由调用结果决定。

使用 [原菜单模板](../../docs/archive/phase0/templates/menu_collection.csv)。E 组先核对窗口、餐次、日期、固定份价、供应与来源，保留原始价目表及核验证据；配料未知填空。A 组检查 CSV 后在单独的 SQLite 文件试导入，避免覆盖已有菜单。

```powershell
$env:NUTRICAMPUS_DB = 'data/verified-menu.sqlite3'
python -m services.api.core --check-menu <已核验CSV路径>
python -m services.api.core --import-menu <已核验CSV路径>
python -m services.api.server
```

将示例路径替换为实际文件路径。每次导入原子替换单日期、单餐次快照。更换餐次前由负责人重新核对并导入。结构校验涵盖来源与审核字段、币种单位要求中的整数分、日期、供应和重复编号；事实由人工对照原始资料。未核验供应无法进入配餐，采集菜的营养量缺少依据时显示未知。演示数据有独立标识。

执行 `python -m unittest discover -s tests/backend -v`。集成测试通过真实本机 HTTP 调用测试数据库，用本地替身验证未交付模块的接入路径。冻结版校园模式已验证真实 HTTP、Edge、SQLite 与 CP-SAT。模型替身覆盖降级流程。历史真实模型结果及失败见 [最终交付](../../reports/delivery/INDEX.md)。


## Windows 一键启动

在仓库根目录运行，默认规则模式。脚本检查 Python、OR-Tools、校园 SQLite 和模型模式，并打开工作台。已有离线依赖、无需联网安装时加 `-SkipInstall`。

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-campus.ps1
```

使用真实文本前，在自己电脑上把 `.env.example` 复制为 `.env`，填入 `MODEL_API_KEY`，确认模型、余额及本轮预算。使用以下命令开启。视觉测试期间可将 `VISION_MODEL_ID` 留空，保留文本、规则和 CP-SAT。模型调用的脱敏用量保存在 `test-results/launcher/server-*.stderr.log` 的 `model_call` 行，实际费用以供应商账单为准。

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-campus.ps1 -Live
```

模型调用失败时在工作台的条件表单生成规则方案。规则配餐继续读取校园 SQLite 和同一约束。使用 `POST /api/knowledge` 的 `{"question":"…"}` 入口调用已合并的 BM25。正式语料为 9 条获准教育用片段。规则模式返回 BM25 摘录及来源，证据不足时空引用。网页知识入口已接入。

## 浙江工业大学校园参考菜单

使用已获准的 E 组菜单 CSV 及包含其来源编号的登记 CSV。目录命名不影响导入，学校和食堂按 CSV 字段及可选映射识别。若原始编号与实际名称不同，`--locations` 指向 UTF-8 JSON，格式为 `{"school_ids":["原学校编号"],"canteens":{"原食堂编号":"养贤府"},"windows":{"原档口编号":"档口名称"}}`。配置中的学校编号只列属于本次浙江工业大学采集的编号。

```powershell
$env:NUTRICAMPUS_CAMPUS_DB = 'data/campus.sqlite3'
python -m services.api.campus_menu --menu services/api/campus_data/zjut-20261202.csv --sources services/api/campus_data/zjut-20261202-sources.csv
python -m pip install -r services/api/optimization/requirements.txt
$env:NUTRICAMPUS_OPTIMIZER_MODULE = 'services.api.optimization'
$env:NUTRICAMPUS_AGENT_MODULE = 'agents'
$env:NUTRICAMPUS_ENABLE_LIVE = '0'
python -m services.api.server --port 8000 --web-dir apps/web --menu-mode campus
```

导入输出原始行数、入库数、待处理数及食堂和类别统计。重复或无法确定来源、类别、固定金额、价格单位的数据留在本地 SQLite `campus_candidates` 表。含原始文本的数据库应留在本地。通过结构检查的 OCR 参考项在 API 中标记为采集数据、待人工核验。原样保留人工核验资料的核验状态，实际供应与未知配料继续显示未知。价格和供应情况以食堂实际为准。

`--menu-mode demo` 打开独立的 27 道演示菜。`--menu-mode snapshot` 保留旧单餐快照。`NUTRICAMPUS_MENU_MODE` 可以设置默认选择，命令行优先。校园库缺失会报错，避免在答辩时误用演示数据。

预算、食堂、明确排除与严格配料约束逐层复核。不吃辣采用已确认或参考不辣，未知及辣菜排除。A 使用 C 导出的 10,000 条容量，1197 条校园数据可直接参与求解。超过真实容量时接口返回带原因的降级结果。缺少 OR-Tools 时由 C 使用有时限的枚举。离线性能对比使用以下命令，结果记录逐次状态、请求范围、求解器、耗时和约束检查。

```powershell
python -m reports.experiments.campus_reference --repeat 3 --require-cp-sat --out test-results/campus-reference.json
```
