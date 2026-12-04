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


## 2026-12-02 · 第二阶段：校园规模适配、同条件性能与真实性边界

### 基线、授权与分支

从最新 `origin/main@6eda46d25267841e44fc7bb903e9fe45b42e2917` 建立独立分支 `task/TASK-010-campus-scale`；PR #11、#12 已合并。正式任务板TASK-010为C进行中。本轮完整读取AGENTS、TASKS、本组任务包、API合同、现有C实现/测试、TASK-006框架与E题集说明、A离线接收记录。只写C优化目录、tests/optimization、本日志及C证据；不改A/B/E代码、公共合同或工作流。

用户本轮要求继承算法处理1479候选规模，并明确选择不连接GitHub。遵循该选择，不再请求登录或尝试外部写入；最终提供可网页上传的增量文件包和独立PR正文，不声称PR已创建。原始实现提交 `ff0c472`，规模观测的manifest记录其完整SHA。后续修改仅为TASK-006命令/配置说明与相应回归，不改变已实测的求解器或规模runner源码；逐项SHA与当前实现一致。除首轮manifest干净，其余轮git_dirty来自之前新生成的结果目录，求解与runner源码保持同一版本。

### 实际修改

- C本地菜单资源上限从500改10000，导出MAX_DISHES；公共Conditions中的ID数组仍限500，不擅改A导入上限。
- 保留原枚举/CP-SAT模型及 `(-保留数,-类别偏好,价格)` 主目标。新增单项硬过滤、同食堂槽位最低价下界和等价签名前三缩减，两后端相同处理。组合完整性、之前菜品、明确辣菜和食材排除信息不被全局价格截断丢失。可用prune=False保留未缩减基线，给出逐方案穷举回归。
- 独立校验仍检查完整权威菜单事实，减少反复深拷贝；明示称重/未知/冲突计价信息报错、不转换份价。不同供餐ID的同名菜保留，重复ID/非正/非整数价格拒绝。面食、盖浇饭、黄焖鸡米饭按明确category参与完整套餐或三槽，不从名称猜类别。未知配料不能满足排除，采集菜营养保持unknown。
- 增加validation/import/filter/build/search/verification/total分段计时，以及primary_optimal、逐方案plan_optimal、infeasibility_proven。冷导入耗时单独记录并包含在完整延迟中，排除出活动搜索预算；warmup只在当前服务进程导入依赖，不是一次模型/求解成功声明。
- 旧版导入计入2秒预算具备“导入耗尽预算”机制，受控5秒导入测试验证修复；A历史5.03秒样本无分段数据，不能断言其唯一根因为冷启动。

### A/B联动与边界

只读核对A `task/TASK-008-campus-reference@613a1a3`：仍有500候选门禁和实验blocked_size。C实现已支持10000，A需自行审核更新门禁、提示与实验入口，不能只改C后宣称HTTP已解除500限制。A原CSV导入是整快照替换，不可分批覆盖后声称已保留全部1479条。参考资格、available:null公开供应未知的还原及CSV来源去重由A/E负责，C只接受其协议布尔内部快照。具体请求见PHASE2-INTEGRATION.md。

已在隔离A参考工作树只覆盖C目录验证：原500门禁确会跳过C；仅测试时patch A容量常量到10000，真实CP通过，未知配料仍返回无解，公开供应仍unknown。未编辑A源文件，该patch不是已经发布的A修复。隔离准备首步因源路径误指目标触发SameFileError，改为显式源绝对路径后运行，未把准备失败算为测试通过。

经已合并B.execute及本地模型替身验证两轮换菜，C收到累计排除和当前previous_ids，预算/食堂/偏好保留，低预算无解不放宽。发现B只接收ok/infeasible，C degraded会进入通用错误并丢弃可行盘和超时提示；需要B自行处理，不由C修改B代码。所有模型回应为明确的本地测试替身，DeepSeek/LLM实际请求0。

### 实测与原始结果

Linux/Python3.12、OR-Tools9.15.6755；CPU、源码/数据SHA、clock、线程/种子、每例时限见各轮manifest。未验证第二阶段Windows；A第一阶段Windows42/42不作为本轮源码证明。

- 最终 `python -m unittest discover -s tests/optimization -v`：85项，82通过、0失败、3跳过，2.375秒。跳过的是A未合并参考模块测试。
- 主分支 `python -m unittest discover -s tests/backend -v`：27通过、0失败，5.546秒。
- 隔离A参考分支 `python -m unittest discover -s tests/optimization -p test_a_reference_compatibility.py -v`：3通过、0失败，0.456秒；其原有 `tests/backend/test_campus_reference.py`：4通过、0失败，2.386秒。
- 主C真实HTTP/隔离SQLite1479合成记录测试明确确认cp_sat事件，不把静默回退计作CP启用。

冻结实现后按顺序、没有并行CPU性能测试作业运行四轮：

1. `python -m services.api.optimization.scale_experiments --out services/api/optimization/results/phase2-mixed-20261202 --repeat 3 --profile mixed`：288完成、0超时。
2. 同命令 `--out .../phase2-combo-20261202 --profile combo-heavy`：288完成、0超时。
3. 同命令 `--out .../phase2-triple-20261202 --profile triple-heavy`：288完成、0超时。
4. 同命令 `--out .../phase2-triple-unpruned-20261202 --profile triple-heavy --no-prune`：288观测、211完成、77枚举超时，CP无超时；CLI退出1如实保留。

四轮共1152观测，1075完成，77未完成，无运行错误；2902个返回方案0硬约束违规。445对双方首选已证明最优全部一致。未缩减轮126对可行目标91对相同，35对不同也保留；其中只有67对双方首选已证最优，不能将其余59对未证最优结果纳入最优一致率。备选超时而首选已证最优与完全完成分开报告。

每轮27菜为V3演示，100/300/500/1000/1479为合成。全观测含冷启动、错位/无解条件及不利结果；mean、P50、P95、max、超时及证明状态见完整CSV/JSON，曲线PNG/SVG/PDF及解释在results/phase2-summary-20261202。均值混合8种场景，不能解释成某一固定请求的速度或真实菜单性能。未缩减枚举约2秒的平台是时限截断，不是完整穷举耗时。

TASK-006首次尝试外部注册enumeration被A CLI保留槽位规则拒绝，退出2、无结果目录。未改A代码；修正为仅外接C CP-SAT、保留A枚举，并增加配置回归测试。最终使用E的runtime_holdout_v1.json：21题，63观测通过、63缺适配器blocked，其中8优化和5HTTP为演示合同夹具、8RAG待人审。官方CLI的A枚举与C预处理不同，结果只作合同/冻结候选回归，不据此作公平规模速度排名。

### 真实菜单状态

1479是A/E文档报告的OCR草稿数，不是本轮实际可导入记录数。当前main逐行OCR和原始ZIP未公开；A参考分支也注明新版ZIP尚未落盘。已向用户请求有授权的内部快照/模式；定向资料文件名检索未找到E/NutriCampus包，未读取无关资料。本轮真实菜单快照收到0条、真实菜单实验0次、真实通过率null，完整可导入参考菜单规模未知。保留blocked状态，不合成价格或配料后冒充真实菜单。收到同版快照后追加新run_id，不覆盖当前结果。

### 实际AI、工具、开发Agent和人工

ChatGPT Work/Codex，具体开发模型版本不可核验，model=null。本轮实际复用三个开发子Agent：independent_validator改容量/计价与独立校验测试；experiment_harness实现规模runner/统计/曲线和测试；solver_tests独立逐方案穷举、规模HTTP与超时回归。主线程完成候选缩减、时限分段、A/B实测、官方框架接入修正和最终交付；每个Agent只写指定C文件。没有新增产品Agent或付费模型调用。

实际手动读取并按说明执行资料文件检索；未安装外部Skill，未虚报TDD等命名Skill。Git/Python/unittest/pip/OR-Tools/Matplotlib为工具或库，Matplotlib仅用于精确数据曲线，不是产品依赖；没有生成式图片。模型token/开发费用未知，未从订阅推算费用。

用户提供第二阶段任务并选择不连接GitHub是本轮真实人工决策；没有虚构E逐行人工审核或第二阶段Windows验收。A/B公共变更与真实菜单/正式金标仍需对应组审核。

提交前正式证据校验：`python scripts/validate_evidence.py` 全仓153条事件通过；C本轮新增24条，保留第一阶段21条。`git diff --check`通过；全部四轮manifest的实现SHA与当前源码一致。新增PR-PHASE2.md为可直接使用的独立PR正文；按用户选择不连接GitHub，不声称已推送或创建PR。

交付整理仅将四份机器summary.json紧凑序列化，并逐份核对json.loads前后完全相等；原始observations、源码快照、运行ID和指标均未删除。图表汇总中的summary文件SHA随之更新，避免PR出现大量纯缩进噪声。此为格式整理，不重复计为实验。

全分支最终diff检查发现Matplotlib SVG路径行末空格及CSV默认CRLF被Git判为尾随空白；统一CSV LF并去SVG行尾格式空白，CSV解析前后完全一致、SVG重新解析有效，报告生成器同步规范化。不删除任何统计值或原始观测。修复后再次检查完整分支差异。


## PR #13 后续检查：资料阻塞已解决并补做1197条参考快照实测

用户要求复查“新版ZIP与逐行菜单仍不可用”是否解决。只读fetch确认最新main为fd397717ad1c0826edb65e5eafa8ab7d03ff5092，PR #13已合并。实际公开文件为services/api/campus_data/zjut-20261202.csv及来源登记CSV。旧datasets/README尚未同步，A新日志与实文件已经更新，不能继续凭旧README判断无数据。

实际导入复现1479→1197、282候选，养贤府767、家和堂430；规范化快照SHA为ba1d7fb99deb1f294eae4d24ed3777210f61d623be1ff3d5a3488e08a2eed480，与A完全一致。公开CSV SHA为df9892e235b552aa9d94ec13633d9e91ecd9319da83ec93e6867126a2b1e41bc。全部1197仍needs_review/supply_status=unknown，四个配料/口味标签均未知，内部available=True仅为A参考资格映射。数据类型明确campus_reference，不是已核验单餐。再用保存的export_snapshot.py导出一次，字节与实际运行输入完全相同；不复制原始照片或私有ZIP。

联调发现新A格式支持固定计价单位个/根/只，且大量完整套餐price_basis=package、price_unit=份；旧C过严要求份/套及package绑定套，导致首个完整输入校验失败。C按A明确固定数量单位校验，保留价格/单位/类别原样，不除以件数、不过秤、不凭单位猜套餐。price_basis=package仍要求套餐类别，称重与未知单位继续拒绝。新增真实公开CSV、快照SHA、固定单位及两食堂CP回归。

同步origin/main到原独立C分支，未编辑A/E源文件。初次全C测试因新A500门禁出现1failure+1error，原输出保留。两个“大于500且强制走C”的集成用例明确标记为待A解除门禁的skip；A门禁及测试覆盖后CP启用的独立测试继续运行，不以修改A源码或静默回退伪造通过。最新89项C测试87通过、2skip，0失败；后端31通过。原85项结果不覆盖。主算法仍支持10000，A主分支常量仍500，产品全量HTTP尚未闭环。

实测源提交a9e858d，用同版完整1197内部参考快照调用scale_experiments，--sizes为空、--snapshot-kind campus_reference、--repeat3；8种条件、两后端共48观测，48完成，0超时，108盘0硬约束/预算违规。24对均完成，18对双方有解且首选已证最优，18对目标一致；低预算和noEgg均按未知事实正确无解。营养unknown。枚举mean44.827/P5041.916/P9558.845/max82.495ms；CP mean65.577/P5051.294/P9585.461/max386.768ms，n各24，包含首次冷导入，未删除CP较慢的结果。为小样混合场景的参考菜单实测，不代表真实供应、营养测量或所有校园请求。

原48条观测、manifest、summary、runner-source及新导出复现程序/输入审查/测试输出在services/api/optimization/results/real-reference-1197-20261202。原四轮合成数据的源码SHA对应ff0c472，不改写历史manifest；本轮因单位校验修复，validation.py SHA与旧版不同，新manifest记录实际a9e858d源码。既有real-menu-status.json的blocked为早期基线状态，最新数据事件沿用原event_id更新为收到参考快照，保留历史说明。

本轮没有调用付费模型、没有新增开发子Agent或Skill；继续遵循用户不连接GitHub的选择，准备更新的网页上传包，不声称已创建PR。

## 2026-12-04 · B 反馈：预算变化与重复餐盘

- 基线 main `0e2bf9e3d36c1ce1783da5e7e14d2412d9ed6d6a`，新本地分支 `task/TASK-010-diverse-plans`。继承 TASK-010；不写其他组代码，不调用付费模型，不额外加载 Skill/开发子 Agent。按用户现有手动上传方式提供更新包，未推送远程 PR。
- 三盘都按最低价及旧便宜代表缩减是根因。保留首选原目标，备选按同名重叠与预算余量软档位；精确价格分组的三代表轮换保留不同名字/备用ID。未知配料不变，不改成false；无解时仅在不计预算仍无忌口安全菜的情况下说明提高预算无效。
- A 真实校园HTTP：家和堂5元候选38，三盘5/5/5；30元候选425，现为5/17/22。1197行仍全部needs_review/供应未知/营养未知，不能解释为已核验单餐。
- C96项95通过1跳过，后端34通过。正式参考before/after120次全部完成216盘零违规；新版本两后端18/18可行首选目标一致。TASK-006优化各24通过，15/15首选目标一致；15HTTP通过（含替身），其他63blocked。
- 新目标六规模一次冒烟96次71完成25超时（枚举21/CP4），216盘零违规。严格差异/价位目标耗时更高，保留degraded和未证最优，不套用旧目标曲线。大规模测试改为验证时限内安全可行解及准确降级，小样仍逐盘完整子集oracle核对。初稿失败及120次初稿观测完整保留，关闭测得扩张的CP presolve后参考正式运行无超时。初稿没有单独源码快照，只保存当时哈希，不能声称逐字复现中间版本。
- 待A/D处理预过滤空候选的原因传播及前端无条件“提高预算¥5”；D已有相关远程任务分支，未在此main。E需人工核验能拼完整餐盘的肉蛋标签；B仍需转发degraded安全可行解；Windows未测。C无法从A传入的空数组恢复被过滤的配料信息，不宣称产品全部闭环。
- 详细复现/性能局限/各组交接：`services/api/optimization/DIVERSITY-HANDOFF.md`；原始结果 `services/api/optimization/results/diversity-20261204/`；事件 `TASK-010-C-diversity-20261204-001` 至 `007`。

## 2026-12-04 · PR24 三项追加：预算上界、展示顺序、会话轮换

- 在 PR24 `9055a63` 的原分支 `task/TASK-010-diverse-plans` 继续，合入本次读取的 main `934ad87`。按用户已有手动上传方式提交；不推送远程、不发布评论、不改其它组代码。先读当前AGENTS、TASKS、任务包、合同/Mock、证据schema和TASK-006协议。查阅浏览器适用规范并发现工具后，用Git读取PR代码，没有浏览器API操作，也未新增/调用开发子Agent。
- 独立价格向量审计证明家和堂、养贤府固定无忌口/口味不限时15/20/30元都能恰好达到预算；家和堂有27/29元。原类别分/previous_ids优先及预算中间档位导致低价盘。产品solve改为预算优先：先证明可行最高价、预留省钱盘，前两盘近预算、价格非增序，范围内避开近期菜名组合并尽量减少配菜重叠。同名低价保留不能压掉同名高价可行盘；精确价格代表数随近期历史扩展。
- 新内部关键词recommendation_context含近期20盘和显式required_ids，后者每盘硬满足并独立复核。previous_ids是自动最近已选的软提示，不自动当成用户锁定。无法满足显式保留时返回无解，不删除条件。超时保留安全可行解并准确区分上界证明、首推排序和省钱阶段证明。
- 家和堂三档现15/15/4、20/20/4、30/30/4元；养贤府15/15/2、20/20/2、30/30/2。全部是参考记录形式可行，不代表已核验单餐或当日供应。C严格未知配料不放宽；main的A/E模板营养估算按合同保留参考标记，未写回硬标签。
- 最终C109项108通过1跳过，后端35通过。最终正式验收74次222盘零违规0超时，真实参考两后端各连续5轮首推5种；另有显式固定主食5轮、小样全子集/随机条件oracle、会话隔离、同名不同价、真实10.50上界及多阶段超时测试。最初96项里旧HTTP断言因A新营养模板method失败1项，保留日志并改为核对A权威模板和估算警告；中间106/108项及三批74次记录/源码快照均保留，不删不利结果。
- 当前真实A HTTP没有转发历史，5次首推只有1种；受控测试forwarder转发后5次为5种。该forwarder仅是C测试组合，不是A/D已改代码或浏览器已闭环的证据。A/D需批准可选字段、显式转发关键词、复核required_ids、分别维护用户保留与自动previous_ids，并按会话/条件隔离历史；B对话工具回调同样需对齐明确保留。已提供具体提案，未声称得到其它组确认。
- TASK-006直接研究入口保留旧目标，冻结优化两变体各24/24、15/15可行首选目标一致；HTTP15通过，其余63blocked。该成绩不是新产品策略评分，产品诊断使用budget_first_v2及legacy_objectives区分。
- 详细提案/边界/复现见 `services/api/optimization/BUDGET-FIRST-HANDOFF.md`；最终证据 `services/api/optimization/results/budget-first-20261204/acceptance-reviewed/`，独立审计、两后端与HTTP五轮、源码哈希和报告曲线完整保留。未调用付费产品模型，Windows和实际网页连点待A/D正式接入后验收。

## 2026-12-04 · 定向换菜门禁：无需等待D

- 按最新指令，基于已交付17b361a直接测试C，不等待A全部工作或D历史功能。读取菜单确认家和堂南昌拌粉有0012（7元）与0367（10元）两条，煎蛋0001（2元，配菜）；逐条按准确ID锁定。
- 原盘包含指定拌粉、煎蛋及一份同食堂蔬菜，经A校验后，向C传required_ids=[指定拌粉]、excluded_ids=[0001]，预算3000分，食堂家和堂、prefs空、taste all。生产CP-SAT与枚举共4次12套全部保留正确ID、排除煎蛋、存在替换配菜、权威价格相符且不超预算；C含required的独立复核与A校验全通过。两条拌粉各三盘总价30/30/10与30/30/13元。按菜品ID排除，卤蛋未被擅自归为禁忌；肉蛋原标签保持未知。
- 增加一项双ID/双后端定向回归，真实参考专项6项通过。未修改solver.py、budget_policy.py、validation.py；Git差异与SHA256均确认算法保持原样，不额外跑无关大实验。不加载额外Skill，不调用子Agent、付费产品模型或浏览器。
- 已保存原始餐盘/参数/状态/两套校验、来源及代码哈希：services/api/optimization/results/lock-nanchang-swap-20261204/。AI传递未测。后续A接通后用网页原话联调，未把准确ID传到C由A/B查链路，正确入参却未保留由C查算法。D会话历史独立并行，不再作为此轮换菜门禁。
