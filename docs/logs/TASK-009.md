# TASK-009 · B 组实际开发记录

## 2026-12-01 · 接入现有工程与职责核对

- 成员：B；本地分支：`task/TASK-009-agent`。
- 基线：main `7e684c9955889f8fac080aaa835ec8a5dcc5a0ca`。
- 已核对 PR #2 合并提交 `88aef45`，正式公共接口已进入 main；PR #4 合并提交 `0ceebb8`，开发证据规范已建立。
- 任务板当前将 TASK-009 标为待开始。本轮按用户最后提出的疑问，先解释七份附件、五组职责及 B 的边界，并读取现有工程；尚未实现 B 业务模块，不声称交付或通过业务验收。

### 实际读取

完整读取用户提供的 A/B/C/D/E 指令、包内 README、AI-DEVELOPMENT-RECORD。读取仓库 README、AI_START_HERE、AGENTS、TASKS、PROJECT_STATUS、DECISION_LOG、CONTRIBUTING、contracts/API.md、contracts/mock.json、taskpacks/B-AGENT.md、agents/README.md、services/api/integrations.py、config.py、core.py、docs/evidence/README.md、schema.json、B/README.md 及任务日志模板。另查阅实际提交历史和远程任务分支。

### 正式协议与交接

- `run(payload, solve, menu)`：B 接收 A 注入的查询和求解工具，不复制数据库或 C 的算法。
- 金额以人民币整数分传递；事件仅采用 `{node, status, detail}`。
- 确认硬条件必须跨轮保留，歧义和冲突追问；降级、测试替身、真实模型调用分别说明。
- A 的现有外层校验仍以原 payload 独立复核，因此未来若允许对话放宽或替换既有硬条件，需先与 A 核对确认/状态传递方式；本轮不擅改公共合同或 A 的适配器。
- 附件要求“统计系统未建时先记录”；main 已具正式 schema，使用 `docs/evidence/B/TASK-009.jsonl`，不创建全局统计或修改其他成员记录。

### 工具、AI 与真实性

- 平台：Codex。具体服务模型版本无法从可见工具可靠核对，记 null。
- 实际工具：PowerShell、Get-Content、Git、rg、网络读取工具。未使用开发子 Agent，未运行产品 Agent，未安装或执行本任务专用 Skill，未调用产品模型 API，未进行付费请求。
- 本轮用户关键要求：继承最新 main；本人负责 B；完整阅读记录要求；解释多份文件和分工，避免越权写入。

### 失败与限制

- 网页读取 GitHub 未成功；首次 Git 网络访问失败，取得只读网络权限后 `git ls-remote` 与克隆成功。
- GitHub 公共 API 返回 403 rate limit；改用实际 Git 历史核对版本与 PR 合并事实。
- `python --version` 命中了 WindowsApps 的不可执行占位程序。本轮未安装运行时，未执行 Python 测试或官方 evidence 校验器，不声称测试通过。后续代码开发前需定位可用 Python。
- 本轮未上传 GitHub、未创建 PR、未修改任务表或公共统计。远程在核对时未发现 `task/TASK-009*` 执行分支，本地建立本人任务分支。

### 本轮文件变化与验证

仅新增本人 `docs/logs/TASK-009.md` 与 `docs/evidence/B/TASK-009.jsonl`。执行 Git 状态与差异检查；结构化记录使用正式字段。没有业务代码变更，业务测试、实时模型与端到端验证均未执行。

### 待人工确认与依赖

E 的真实菜单、知识片段和模型连通性结果尚未在本轮发现；真实调用依赖已授权模型与预算，图片识别依赖获许可图片。以上属于依赖，不将计划或替身写成真实调用证据。

## 2026-12-01 · 第一阶段文字闭环实际开发

用户明确询问 B 是否需要真实模型 API、担心本周交付后，继续实现文字闭环，不重建整个项目。再次核对远程 main 仍为上述 SHA。

- 新增 `agents/__init__.py`、`agents/model.py`、`agents/workflow.py`、`agents/TEXT_WORKFLOW.md` 和 `tests/agents/test_workflow.py`，仅写 B 授权目录及本人日志、证据。
- 默认禁止真实调用；只有后台 live flag 与模型配置齐全时才可请求。环境变量沿用正式后端配置，未修改共享依赖。
- Supervisor 为结构化模型节点；Planning 为注入工具调用；Review 为复核与模型解释节点。使用 Python 标准库轻量工作流，未声称使用 LangGraph 或三个自治智能体；测试替身与真实模型严格区分。
- 关键 Prompt v1 为源码中的 `SUPERVISOR_PROMPT`、`REVIEW_PROMPT`；迭代增加解释数值、链接和超范围词语拦截。该检查不能保证解释语义全部正确，仍需真实调用与人工验收。
- 复用 A 的 `validate_plan`，保留原始与收紧后的条件；模型不能修改工具金额、菜品与营养事实。放宽条件仍要求用户通过表单确认，公共合同未变。
- 模型调用元数据仅含脱敏运行标识、模型、耗时、状态、供应商返回的 usage；未知费用为 null，不记录凭据、隐藏推理、原始请求或错误响应。
- 通过内置依赖定位工具找到 Python 3.12.14，修复此前命中不可执行 WindowsApps 占位程序的问题。没有安装外部 Skill 或创建开发子 Agent；具体开发模型版本仍未知。

### 实际测试

1. 初始版本 `python -B -m unittest discover -s tests/agents -p 'test_*.py' -v`：20 项通过（工具实际输出），随后补充两项回归。
2. 修改后同命令：22 项通过、0失败、0跳过；输出 `tests/agents/validation.txt`，run_id `TASK-009-B-tests-20261201-r2`。
3. `python -B -m unittest discover -s tests/backend -p 'test_integration.py' -v`：7 项通过、0失败、0跳过；输出 `tests/agents/backend-integration-validation.txt`，run_id `TASK-009-B-backend-20261201-r1`。没有修改 A 的测试。

测试实际使用应用内置 Python 的绝对路径替代失效的 python 别名。所有模型输出均来自明确标记的替身；真实产品模型请求数为0。

### 未完成与待验证

尚无产品密钥、调用预算和真实调用授权，因此未做实时冒烟或真实模型实验；没有全前端端到端验证。BM25 RAG、E 语料适配、菜单图像草稿识别尚未实现，不计为已完成；TASK-009 不标为全部完成。未推送或创建 PR，公共任务表和其他成员文件保持原样。

交付前检查：正式 scripts/validate_evidence.py 退出码 0，当前全仓42条事件通过格式核验（不是42项B测试）；git diff --check 退出码0。仅本人授权范围有改动。

## 2026-12-01 · GitHub 提交能力验证

用户要求优先完成12月7日汇报第一版，并明确要求验证GitHub提交操作。说明菜单图像识别仅指菜单价目表转待核验草稿，不是逐菜称重或识别人像。

- 本地阶段成功：仅暂存B所属9个文件，git diff --cached --check通过；建立提交 d3c7af71a994bf5d72fb25494c9f7399f6618a8c，分支 task/TASK-009-agent。没有提交 main 或其他成员文件。
- 远程阶段未成功：git fetch origin main 返回 Connection was reset；HTTP/1.1重试长时间未完成，已中止。实际 git push --set-upstream origin HEAD:refs/heads/task/TASK-009-agent 返回无法连接 github.com 的443端口。因此不能确认写权限，不声称已上传或创建PR。未强推。
- 使用 plugin-management:plugin-management 0.1.0，手动读取 C:/Users/Dell/.codex/plugins/cache/openai-curated-remote/plugin-management/0.1.0/skills/plugin-management/SKILL.md。实际执行搜索和建议步骤；找到GitHub插件但未安装/连接，需要用户通过正规授权界面操作。没有索取密码或Token。
- 开发模型版本仍未知；没有创建子Agent或发起真实产品模型调用。
- 该段是本地提交后的记录；后续将作为独立记录提交，不将本地SHA冒充远程GitHub链接。

## 2026-12-01 23:02 +08:00 · GitHub 上传验证成功

- 因用户切换工作目录，将原B任务分支连同 d3c7af7、f7b5f0a 两个本地提交完整克隆到当前D盘工作目录，保留历史，没有重建业务项目或丢弃既有成果。
- 受限环境的Git子进程曾报MSYS权限错误，按执行审批要求在获准环境重试，本地继承成功。
- Git直连仍出现网络重置或低速超时。检查发现本机已启用HTTP代理，随后只对本次Git命令使用现有代理，不修改系统或全局Git网络设置。
- git fetch origin main 成功，FETCH_HEAD为 7e684c9955889f8fac080aaa835ec8a5dcc5a0ca，与开发基线相同。
- git push --set-upstream origin HEAD:refs/heads/task/TASK-009-agent 成功，新建远程B分支，未修改main，未使用强推。
- git ls-remote 读回远程 task/TASK-009-agent 为 f7b5f0a604503d9e9b988a38efadc808b5e94cec，与本地HEAD完全一致，实际证明远程上传成功。该SHA是补充本记录之前的已上传提交。
- 本次仅验证GitHub代码上传，未启用产品模型、未调用DeepSeek、未购买额度、未创建或合并PR。下一步由A审核B分支并安排真实模型联调。

## 2026-12-02 · TASK-004/009 真实 DeepSeek 联调准备

- B 联调分支 `task/TASK-009-deepseek-live` 基于 GitHub main `6eda46d25267841e44fc7bb903e9fe45b42e2917`。复核 AGENTS、B 任务包、API v1、环境模板、Agent 模型和工作流、A 的环境读取/接入/启动说明。保留既有 B/C/D 模块。
- 创建 Git 忽略的本机配置和独立演示 SQLite 路径，确认配置检查时没有进程、用户或机器层级的同名非空覆盖变量。文本模型名和密钥留给 E 确认、由用户在本机填写；不保存或回显密钥。测试进程显式关闭 live。
- Windows Python 3.13.9 虚拟环境按 C 组依赖文件安装 OR-Tools 9.15.6755。初次受限安装未能解析依赖，获准后从 PyPI 重新安装成功。实际工具为 Codex、PowerShell、Git、Python、pip 及 unittest；未调用开发子 Agent 或外部 Skill。
- 使用本地虚拟环境执行 `python -B -m unittest discover -s tests/agents`、`... -s tests/optimization`、`... -s tests/backend -p test_merged_components.py`、`... -s tests/frontend -p test_frontend_contract.py`，分别为 22、42、1、7 项通过。模型场景使用测试替身；合并联调用实际 CP-SAT 和本地 HTTP。
- 独立本地 HTTP 冒烟检查使用 27 道演示菜，首页、菜单、配餐和对话均返回 HTTP 200。确认 Agent 模块加载，`/api/plan` 发出 `cp_sat:` 完成事件。各个候选在 1500 分以内，菜品鸡蛋标签均为 false，并经项目验证器复核。模型关闭时 `/api/chat` 给出 `needs_clarification`、`rule`，没有返回未经确认的餐盘。本机脱敏输出留在忽略目录 `test-results/task-009-deepseek-preflight/`。
- 真实供应商请求 0 次。连通与认证、文字生成、JSON、真实 Supervisor/Review、真实对话内的 CP-SAT 和浏览器对话仍待本机配置及授权。没有模型使用量或费用可记录；前端 HTTP 合同检查不能作为真实浏览器对话证据。没有改业务代码、其他组模块或公共接口。

## 2026-12-02 · 真实 DeepSeek 与 CP-SAT 联调

- 测试基线 `6eda46d25267841e44fc7bb903e9fe45b42e2917`，Windows Python 3.13.9、OR-Tools 9.15.6755。E 确认正式地址和 `deepseek-flash`，授权 1 次认证与至多 12 次生成。使用当前电脑 Git 忽略的配置及独立演示数据库；菜单 27 道，全部为 demo。
- 真实供应商回包共 1 次 GET、12 次 POST，均为 HTTP 200。文字探针返回 `OK`，JSON 适配器返回 `{"ok": true}`。供应商返回模型 `deepseek-flash`，输入 20,913、输出 2,230、总计 23,143 Token；账单金额未取得，费用记为未知。逐次状态、耗时、Token 在 B 的 TASK-004 JSONL。供应商 HTTP 成功与业务成功分别记录；费用未知不记为零。
- 首轮 REST 测试中，15 元、不吃鸡蛋成功。Supervisor、Planning、Review 与外层 validate 均完成，实际 CP-SAT 产生已复核候选。指定二食堂且不辣的请求完成 Supervisor 和 CP-SAT，但 Review 降级。原始供应商文案未保存，因此无法定位这次具体哪一条字段或词语触发。
- B 针对官方 DeepSeek 结构化短任务关闭默认深度思考，避免将较多推理开销占到解释请求上。明确 Review 要求，纠正对「多元」这类非数值用词的误拦，对数值、链接和超范围说法仍拦截。Review 失败分类只保留安全标签。
- 首轮 Chrome 因脚本在页面完成加载前读取 DOM，浏览器未形成已验收的真实对话；Chrome 阶段未消耗模型额度。随后用同一池、同一授权完成 REST 复测。二食堂、不辣通过；第一轮换配菜通过，保留主食 `b3` 且排除 `b9`。第二轮 Supervisor 和 CP-SAT 通过，Review 仍因解释表述检查降级，无未核验方案返回。跨轮使用 `previous_ids`，第二轮请求保留上一轮排除项。没有重新发认证请求，无超额度请求。
- 针对第二轮暴露的故障，Review 改用经核验的食物类别、目标和营养来源类型，不再传原始用户文字、价格或营养克数。审核失败统一返回 `degraded/rule`，避免外部把失败解释当模型成功。新版本通过 B 组 26 项、合并 HTTP 1 项、前端合同 7 项。超时、无效解释及降级用替身验证。
- 修正等待页面 DOM 的方式后，用实际 Chrome 验证关闭真实模型时，能加载 27 道演示菜、生成餐盘、看到「规则回退」并确认替换。此次 Chrome 回归无供应商调用。调试用 websocket-client 1.9.2 只安装在本机虚拟环境。读取了 computer-use 技能，实际测试复用仓库 Chrome DevTools Protocol 脚本辅助函数，未使用技能的 Windows 自动化运行时。未调用开发子 Agent。
- 脱敏回包元数据和本机输出保存在 Git 忽略目录 `test-results/task-009-deepseek-preflight/`，正式可共享事件只保留必要字段。最终修复后的真实第二轮和 Chrome 真实对话待重新取得额度复测；本轮不计为通过。未开始必须在实调验收之后才进入的第二阶段。
- PR 提交前在最新 GitHub main `fd397717ad1c0826edb65e5eafa8ab7d03ff5092`（合并校园参考库）重跑，B 26、后端 31、前端合同 7 项通过。全部是本地回归，未追加供应商请求。真实调用仍只覆盖上文的 27 道演示菜。

## 2026-12-03 · 第二阶段代码与真实联调

- 基线 main `fd397717ad1c0826edb65e5eafa8ab7d03ff5092`，继承 PR #15 的 `088b884e030f256489334005ef5b9ae992779814`。A 的公共 HTTP v1、C 求解器和 E 语料均不改写。
- 现有项目虚拟环境使用 Windows Python 3.13.9、OR-Tools 9.15.6755、Chrome CDP 和 websocket-client 1.9.2。模型为 E 确认的官方 DeepSeek `deepseek-flash`。本机已有有效配置；视觉模型名只加到单次测试进程。未向 GitHub 写入密钥或机器配置。
- 真实 Chrome 模式使用 27 道演示菜。连续两轮 `POST /api/chat` 均为 HTTP 200 / `ok/live_model`，各调用模型两次，产品 Preview 显示对话服务并确认换菜。复核 `previous_ids`、主食保留、替换菜排除、价格及食堂口味约束，观察到 C 的真实 CP-SAT 和独立校验。第二轮请求明确重申前一轮要排除的菜。
- 另外三组真实 HTTP 验收通过。新增不吃鸡蛋条件、把预算从 2500 分收紧至 1800 分均有合规候选。试图把已确认的 1500 分提高至 2500 分返回 `needs_clarification`，求解未触发。上述文字和浏览器验收共 9 次模型请求。
- 新增 BM25（中文字符二元组、拉丁词，k1=1.5，b=0.75）、审核门禁、空证据拒答、来源 ID 验证和问答入口。实际 E 语料可用 0 条时确认不发请求。用合成资料实调证明可以在回答中命中并引用检索片段；合成资料不属于正式语料。HTTP v1 没有独立知识问答或引用透传，独立 CLI、Python 函数及实验适配可调用。
- 新增 `agents.preview`，沿用 `/api/menu-preview`。官方 DeepSeek Flash 文档确认图像能力，以 inline base64 方式对自制三行价目牌发 1 次真实请求。端点返回 HTTP 200 / draft，3 个菜名与标价均命中，未涉实拍素材，菜单读取前后相同，图中没有的档口保留未知。
- 提供 TASK-006 六个适配入口，使用仓库运行器对 3 个冒烟用例各测试一遍，共 6 项测量、5 项通过。规则和 LLM 意图都命中全部三个槽；单次 LLM 和 Agent 都通过约束复核（分别 1 次、2 次生成）；合成 RAG 组命中文本和来源，无检索组未命中。这是冒烟对照，不从单一样例推断正式准确率。TASK-006 对照用去 6 次生成。
- 真实生成共 16 次，全部 HTTP 200，输入 24,708、输出 877、总计 25,585 Token，单次供应商时间约 588–1,564 毫秒。未达到 20 次授权上限，未另作认证请求。实际账单未提供，费用记 null。本机保留脱敏调用明细、Chrome 结果截图、合成价目牌与 TASK-006 manifest/observations/summary，路径 `test-results/task-009-phase2/`，正式调用证据在本组 JSONL。
- 本机开发使用 Codex、PowerShell、Python 标准库、Git、Chrome CDP、TASK-006 运行器和 OR-Tools。无开发子 Agent；B 的模型、提示词、BM25 与求解器分别记录。测试替身只用于本机回归，无供应商调用。
- B 组 33 项、优化 42 项、前端 7 项通过。在含本机配置和工具的工作目录跑 A 后端套件时，养贤府 1000 分用例返回降级，CLI 离线启动临时日志清理遇 WinError 32；原样保存首次和复测。对照在干净的 PR #15 快照里，两项均通过；不据此断言阶段二回归或排除环境差异。
- 使用无本机配置的阶段二干净快照和同一虚拟环境复测，B 33、后端 31、优化 42、前端 7，共 113 项全部通过。此前工作目录里的两个失败在干净快照未复现，原始输出继续保留。

## 2026-12-03 · 最终多轮对话修复

- 以 #18、#19 均合并后的 `main`（`20afafef2e06accc4f36b5ced0008d5ada2b3ef7`）为基线，查阅 A 的冻结联调记录。此前的校园菜单实调曾让模型把菜单摘要看成完整菜单，明确降预算仍被追问。先用替身重现这一错误，新增回归在旧代码有 7 个断言失败。
- 更新 Supervisor 提示词，说明菜单摘要可以为空，求解器仍读取完整校园菜单。对可完整识别的预算收紧、指名换菜、保留菜和饮食排除，本地先核对条件，避免误追问拦住求解。既有预算、食堂、口味及排除限制继续校验。明确保留的菜必须出现在返回餐盘里。提高已确认预算、同名菜歧义、保留与排除冲突仍需确认。Review 超时回退仍标为 `rule`。沿用 HTTP v1、CP-SAT、SQLite 和既有双层核对。
- Windows 本机用现有 Python 3.13.9、OR-Tools 9.15.6755 及 unittest，依次运行 `python -B -m unittest discover -s tests/<组>` 的 agents、backend、optimization、frontend，分别通过 40、34、88、7 项。C 组旧 500 行容量兼容项按已更新基线跳过 1 项。开发使用 Codex、PowerShell、Git 和 GitHub，无开发子 Agent 或额外 Skill。
- 用实际本机 HTTP 接口、已导入的 1197 条校园参考菜和真实 CP-SAT，替身固定返回错误追问。6 项通过：第一轮换菜、第二轮换菜与降预算、沿用已收紧预算及两项历史排除、模型收到 0 条菜单摘要时的纯预算请求、鸡蛋配料未知时返回无解、无须模型参与便提示确认提高预算。无供应商请求。用例中的菜单引用是校园参考数据，营养保持未知。
- 获准最多 4 次后，使用现有本机配置实调官方 DeepSeek `deepseek-flash`。首轮从含玉米刀切和麻辣豆腐的餐盘换配菜，保留主食，首选 300 分。第二轮沿用新餐盘和第一轮排除项，把预算由 1500 分降至 500 分并再换配菜，主食保留，两道旧配菜均排除，全部候选 350 分。两个响应均为 HTTP 200、`ok/live_model`，两个回合均完成 Supervisor、真实 CP-SAT、Review 和独立校验。接口复测不涉及重新测试 RAG、视觉或浏览器交互。
- 供应商 4 次 POST 均返回 HTTP 200。输入 1619、输出 236、共 1855 Token，单次耗时 429–808 毫秒。实际账单未取得。脱敏逐次数据保存在本组证据；本机忽略目录 `test-results/final-dialogue/` 留存 `http-mock.json`、`live-summary.json` 和 `live-receipts.jsonl`。
- 多轮接口继续使用调用方传入的 `previous_ids`、`budget_fen`、`excluded_ids`。本轮覆盖了上轮餐盘和历史排除项随请求继续传入的用例。D 的当前页面会更新餐盘，但应用换菜时没有把本轮新排除项写入下轮请求。若要在网页持续排除特定旧菜，可以在下一句明确写出菜名。自动记住排除项仍需 A/D 确定前端行为与条件确认时机。

## 2026-12-04 · TASK-009 最终对话接入

- 基线为 GitHub main `27189ed0152fe5ddbab63b746eb8438d7afd5138`，包含 #24、#26。沿用 A 的正式 Planning 回调和 `confirmed_conditions`。只有本轮明确保留的菜品进入 `required_ids`，上轮餐盘继续作为软偏好。继承调用方确认的锁定，保留预算、食堂、口味、忌口与排除；锁定与排除冲突时追问。
- 使用 Windows、Python unittest、SQLite 和真实 OR-Tools CP-SAT。正式本机 `POST /api/chat` 导入 1197 条校园参考菜品，模型替身在 Supervisor 先返回追问。两个南昌拌粉编号均从当前餐盘找到。0012 第一轮价格（分）3000/3000/1000，第二轮 2500/2500/1000；0367 为 3000/3000/1300，第二轮 2500/2500/1300。12 个餐盘全部保留对应编号，继承煎蛋排除，第二轮继续排除上一轮指定配菜。两组降到 100 分均返回 `infeasible`。
- Agent 独立复核超时可行餐盘后返回 `degraded`，跳过模型解释。已有 A HTTP 专项验证真实短时限空超时；有可行盘的超时用受控结果验证。全量首次运行发现两个 C 旧测试工具只接收两参数。修复为仅新增锁定时传关键词，并拒绝缺失正式终止状态的超时餐盘。一次复测中空锁测试断言误把空元组与空列表作相等比较，改为断言内容为空。
- 最终本机回归 B 44、后端 35、优化 114 通过/1 跳过、前端合同 7。已有 A HTTP 专项的 5 项在优化套件内。证据校验由 CI 复跑。无本轮付费授权，实际 DeepSeek 模型调用 0 次，Token 和费用 0；无开发子 Agent 或额外 Skill，未复测 RAG、视觉或浏览器点击路径。

## 2026-12-05 · 最终 Review 降级修复

- 基线 main `68f4b63359b7e5dd50bc88cf03c7c8c7340d2170`。A 的冻结验收记录有真实第二轮 Review 未收到 HTTP 响应，TASK-006 正式报告保留了该降级和受控 Review 拒绝记录。B 历史也记录过第二轮解释表述审核失败。A 本次反馈为 Planning 成功、三盘已独立核验、Review 拒绝后空盘；仓库证据未给出该次被拒解释原文，不推断触发短语。首次定向模型替身回归在基线复现空盘。
- 全部餐盘独立校验通过后，才进入模型解释的异常处理。生成异常、超时、格式错误及内容审核拒绝均丢弃模型解释，改用固定规则文案，保留原候选和顺序。响应为 `degraded/rule`，Planning 已完成、Review 失败。Review 降级不生成求解超时标记；校验失败仍返回空盘且不会请求模型解释。
- 使用 Windows、Python unittest、SQLite 和真实 OR-Tools CP-SAT。两条同名南昌拌粉分别在真实本机 HTTP 完成两轮换菜，替身在第二轮返回未经核对的营养数值。两次降级均返回三个合规餐盘，保留准确锁定编号、排除项和 25 元预算。最终本机 Agent 46、后端 35、优化 114 通过 / 1 跳过、前端合同 7。模型替身，付费调用 0。工具使用 Codex、Git、PowerShell、GitHub，无额外 Skill 或开发子 Agent。
- 当前网页的对话餐盘展示分支要求 `status=ok`。本轮只提交 B 代码和验证，收到有餐盘的 `degraded/rule` 后如何展示由 D 组接入。
