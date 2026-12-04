# TASK-010 · C 组优化模块

> **2026-12-04 · PR24 后续更新：产品 `solve` 已改为预算优先。** 前两盘接近可行价格上限，省钱盘最后；会话历史与明确保留使用内部 `recommendation_context` 关键词。A/D 尚需批准公共传递方式，当前网页不带历史仍会重复。完整验收与提案见 [BUDGET-FIRST-HANDOFF.md](BUDGET-FIRST-HANDOFF.md)。直接 `solve_cp_sat` / `solve_enumeration` 保持 TASK-006 冻结研究排序；不要把其旧目标成绩当成产品新策略成绩。


第二阶段首次基线：main `6eda46d25267841e44fc7bb903e9fe45b42e2917`；后续已同步 PR #13 的 main `fd397717ad1c0826edb65e5eafa8ab7d03ff5092`。第一阶段历史基线为 `7e684c9`。
复用 A 的 `core._preference`、`core._nutrition` 和 V3 演示菜单，不改动 A 的服务、公共合同、共享依赖或 B/D/E 功能。

## 运行和接入

Python 3.11+；枚举只需要标准库。CP-SAT 为本模块的可选依赖：

```sh
python -m pip install -r services/api/optimization/requirements.txt
python -m unittest discover -s tests/optimization -v
python -m unittest discover -s tests/backend -v
```

现有 A 入口已支持按环境变量加载本模块；无需修改其代码。PowerShell：

```powershell
$env:NUTRICAMPUS_OPTIMIZER_MODULE = 'services.api.optimization'
python -m services.api.server --port 8000
```

POSIX：`NUTRICAMPUS_OPTIMIZER_MODULE=services.api.optimization python -m services.api.server --port 8000`。
请求仍使用 `/api/plan`、整数人民币分及 `contracts/API.md` v1。导出：

```python
from services.api.optimization import solve, validate_plan
result = solve(payload, dishes)  # A 注入同一菜单快照；本模块不访问 SQLite
check = validate_plan(result['plans'][0]['ids'], payload, dishes)
```

`solve_cp_sat` 和 `solve_enumeration` 另可显式调用，支持关键字 `time_limit_s`（默认 2 秒，0 < 值 <= 60）；CP-SAT 支持 `seed=0, threads=1`。这些为 Python 实验配置，不扩展公共 Conditions。`solve` 优先 CP-SAT；依赖不可导入时使用有时限枚举，事件与警告明确标记。直接 CP-SAT 实验入口不回退，防止把枚举性能记成 CP-SAT。

## CSP 与实际目标

候选集为注入的至多 10000 条供餐记录，由导出的 `MAX_DISHES` 给出本模块资源上限；请求 ID 数组仍按现有协议最多 500 项。这个菜单上限独立于 A 的 CSV 单次导入上限，完整导入方案由 A 负责。每条供餐 ID 唯一。严格检查正整数分、布尔供应、可空布尔配料标签和来源；无效参数/菜单抛 `ValueError`，不报告无解。保持 A 的 `all` / `所有食堂` 兼容别名；合同标准不限值仍是空字符串。

对每条合格供餐记录建立二元变量 `x_i`；食堂二元变量 `y_c` 和餐盘模式变量 `t`。只包含以下二选一结构：

- `t=1`：主食、配菜、蔬菜各选一份；套餐不选。
- `t=0`：只选一份套餐。

每条记录最多一次；`sum(y_c)=1`、`x_i <= y_canteen(i)` 保证同一食堂。过滤并在独立校验器重新检查预算、允许食堂、供应 `is True`、排除 ID、明确不含配料标签 `is False`；未知标签不得满足明确排除。不辣要求每道菜明确非辣，想吃辣要求餐盘至少一道明确辣菜。未知 ID 不可成为结果。价格由权威菜单重新求和，不采用生成结果中的自报价。

**下述仅适用于冻结研究入口，不是当前产品 `solve` 的展示顺序。** 首选方案最小化目标元组 `(-K, -G, P)`：K 为保留 `previous_ids` 的菜数（0..3），G 直接继承 A 的运动目标类别偏好（0..2），P 为整数分。strength 优先可辨识蛋白质来源配菜；activity 优先三类结构；balanced 加上谷薯类别线索。该分值是菜名/标签的教育性代理，不是实测营养量，也不构成个人营养达标目标。

首选 CP-SAT 使用等价标量 `((3-K)*3+(2-G))*(budget_fen+1)+P`，保留 TASK-006 首选目标协议。最多返回三个方案，每次完整 no-good 排除已选 ID 集合。2026-12-04 按 B 反馈调整备选：先保留原菜与类别偏好，再最小化与已选餐盘的同名菜重叠，随后接近不同预算档位，最终同分选低价。菜品身份为 `(食堂, 类别, 去空白且忽略大小写的菜名)`，同名菜换档口/ID不计作新搭配；不推断同名菜配方完全一致。

设首选价 `P0`、预算 `B`，两个备选的软目标分别为 `P0+(B-P0)/3` 与 `P0+2*(B-P0)/3`，不是最低消费或必须花满预算。按整数精确比较 `(-K,-G,同名重叠数,abs(3*P-(3*P0+j*(B-P0))),P)`，j=1/2。优先级更高的保留度、类别偏好和差异度可能使实际价格偏离档位；可行菜本来很少或同价时不承诺三个价位。价高不代表营养更好。CP-SAT 分阶段固定高优先级最优值再优化档位与价格；枚举按同一元组排序。CP 阶段锁定仅在模型副本中，不能污染下一餐盘的重叠目标。关闭本次实测会导致大规模预处理扩张的 CP presolve，保持同一单线程、随机种子及时限。最终 ID 平局允许两个后端返回不同菜品。

## 结果和时限

始终包含 `status, mode, plans, events, warnings`；每个返回餐盘都经过 C 的独立校验。A 会再用自己的校验器复核。Python 直接结果另含 `diagnostics`（后端、终止状态、目标、线程/种子和求解状态）；A 的 HTTP 规范化会去掉诊断信息，保留真实事件及警告。

| 情况 | v1 status | 说明 |
|---|---|---|
| 已证明最优，存在方案 | ok | 最多三个独立方案 |
| 已证明无解 | infeasible | plans 为空 |
| 时限到、无可行解证明 | degraded | plans 可为空，不能推断无解 |
| 已有可行解但未完成证明 | degraded | 只返回独立校验通过的方案，说明未证最优 |
| 无效输入 | 抛 ValueError | 服务按现有参数校验返回错误 |
| CP 模型无效 | 抛 RuntimeError | 不吞成无解，交 A 现有异常处理 |

默认 2 秒为验证输入、筛选、建模及三个方案搜索共享的活动时间预算。CP-SAT 依赖导入初始化单独计时，不再将冷导入耗尽搜索预算误判成求解超时。完整调用总耗时仍包含冷导入，结果安全复核完成后才返回，不能当成强制中断的 HTTP 硬实时上限。每次 CP 调用仅拿剩余活动时间，枚举循环检查 deadline。A 可在实际服务进程接受请求前显式调用 `warmup()`；在另一个 Python 进程执行不能预热服务进程。该函数只加载依赖，不代表一次求解已通过，也不调用模型。模块不向模型、网络或持久数据库发请求。

诊断新增 `timing_ms`（validation/import/filter/build/search/verification/total）、`primary_optimal`、逐方案 `plan_optimal` 和 `infeasibility_proven`。首选已证最优但备选未完成时仍返回 degraded，保留首选证明；未证最优的可行解单独标记，不能计作最优或无解。

## 营养来源边界

`nutrition.py` 复用 A 的 V3 确定性区间。全演示餐盘标记 `template_demo`；任一 `collected` 菜品使全部数值保持 null、method 为 `unknown`。v1 Dish 没有核验每份配方和食物成分来源的标准字段，任意附带 nutrition 字段也不会被信任。`recipe_estimate` 和可靠成分来源的数值计算尚未实现，需 A 先批准协议及溯源字段，不虚构称量或数据库结果。

## 实验复现

始终使用新的输出目录，不覆盖旧实验。C 的开发规模对照：

```sh
python -m services.api.optimization.experiments --out test-results/task010-local --repeat 3 --time-limit-s 5
```

输出 manifest、逐次 observations 和 summary；包含实际版本、代码/数据 SHA-256、单线程种子0、每例时限、系统和计时。V3 27 菜及合成 6/12/60/150/300 菜；每组12种条件、每种后端3次，共432次。6/12菜另用所有1/3元素子集做穷举核对；其余用 A 的精确基线核对。所有结果同时经过 A/C 校验，报告预算违例、目标差异、保留度、约束违例率、p50/p95；同价同目标的不同 ID 不判错。输入快照由固定生成函数和 manifest 哈希界定。

接入已经合并的 TASK-006 框架：

```sh
python -m reports.experiments.run --adapter optimization:cp_sat=services.api.optimization.experiments:cp_sat_evaluate --settings services/api/optimization/evaluation-settings.json --out test-results/task010-task006 --repeat 3
```

原始开发结果位于本目录 `results/`，均非 E 的冻结测试集。实际摘要见 `docs/logs/TASK-010.md`。合成规模结果不可外推为真实菜单或答辩机性能；Windows 与 E 核验菜单待团队联调。现有公共 CI 只运行后端和证据检查；A 可审核后将本组测试命令及可选依赖纳入 CI，本组不修改公共 workflow。

实现时核对的官方参考：[CP-SAT 状态](https://developers.google.com/optimization/cp/cp_solver)、[时限设置](https://developers.google.com/optimization/cp/cp_tasks)。使用本地安装版本 API 并实际执行测试；OR-Tools 是库，不计为 Skill 或模型驱动 Agent。

## 第二阶段规模适配

先按预算、食堂、供应、ID、配料与口味硬约束过滤，再按同食堂三个槽位的最低价证明某些单项不可能在预算内出现；独立套餐不受三槽缺失影响。预算下界不跨食堂计算。

两个后端采用同一候选缩减：分组键增加精确整数分价格，禁止用便宜菜淘汰不同价位。每组按规范化菜名优先选三个不同身份，不足三个时轮流补同名不同 ID，最多三个代表。每盘同一组最多占一个槽，第三盘之前最多有两次该组选择：至少三个名字时必有未使用名字；只有一/两个名字时保留的备用 ID 可避开最多两次 no-good。因此针对此前实际选出的餐盘，保留各次条件最优值。只承诺目标值等价，最终同分 ID 可不同；不承诺整个未缩减可行餐盘集合不变。完整菜单仍用于独立复核。随机小样按完整1/3元素子集逐盘核对，另比较 prune=True/False；大规模严格档位优化可能超时，必须保留 degraded 与未证最优标记，不能用旧缩减的性能替代本版本测量。

`prune=False` 可关闭等价缩减，对两个后端保留未经缩减的精确基线和压力实验。`candidate_count` 只有搜索完成且未缩减时才可作为完整可行盘数；其余为null，另记 `reduced_candidate_count`。记录 raw/eligible/feasible_slot/model_candidate/pruned 数量，避免将减少后的搜索空间冒称完整原始菜单。

明确类别是唯一餐盘结构依据：标为“套餐”的整碗面、盖饭、黄焖鸡米饭等可独立入选；不会仅凭菜名把“主食”自动改成完整套餐。默认 v1 价格必须是权威固定份价；若额外携带 `price_basis` 或 `price_unit`，允许 A 明示的固定数量单位（份/套/个/碗/根/只等及正整数数量），显式称重/未知单位拒绝，不转换价格。完整套餐依据category及price_basis判断，不强制其单位标签必须为套。重复供餐ID和非整数/非正价格为错参；同名而不同ID、档口、规格或价格保留。配料未知始终不能满足明确排除；无解警告说明缺候选/结构预算不足及未知配料影响。采集菜营养继续保持unknown。

规模对照（六种规模、三次重复、八种条件；没有真实快照时明确使用合成测试数据）：

```sh
python -m services.api.optimization.scale_experiments --out test-results/task010-scale-mixed --repeat 3 --profile mixed
python -m services.api.optimization.scale_experiments --out test-results/task010-scale-combo --repeat 3 --profile combo-heavy
python -m services.api.optimization.scale_experiments --out test-results/task010-scale-raw --repeat 3 --profile triple-heavy --no-prune
```

规模为27演示及100/300/500/1000/1479合成。原始超时、不利结果、冷启动和可行未证最优全部保留；均值、P50、P95、最大值、完成率、可行率、硬约束违规率和首选目标证明配对分开报告。混合场景的可行率含预期无解题，不等于求解失败率。SVG曲线由原始统计生成，完整总耗时含冷导入；不以合成菜单性能代表真实校园表现。

A 提供已授权的协议快照后，可读取JSON数组或 `{"dishes":[...]}`：

```sh
python -m services.api.optimization.scale_experiments --out test-results/task010-campus --sizes --snapshot <A快照.json> --snapshot-kind campus_reference --repeat 3
```

`--snapshot-kind verified_snapshot` 仅记录提供者的“核验单餐”声明，不代替人工审核；campus_reference表示参考模式。工具不自行把公开的available:null转换为True，应使用A在相同协议下提供的内部求解快照，不复制原始私密OCR到公开仓库。

TASK-006 CLI 保留 A 内置枚举，使用 `scale_experiments:cp_sat_evaluate` 接入 C 的 CP-SAT 作 E 合同题集回归；该官方结果不用于同预处理的规模速度排名。公平规模对照使用 scale_experiments 的两后端，均2秒、相同缩减，CP单线程seed0。详见本模块 `PHASE2-INTEGRATION.md` 与阶段结果说明。

## PR #13 真实参考菜单后续

数据访问已解决：A公开1479条逐行候选，实际可参考1197项，全部待人工核验且供应未知。本轮直接C算法已在1197完整参考快照完成48/48观测、0违规、18/18可行最优目标一致。已修复A固定订单单位兼容；A产品门禁仍500，跨模块调整待A。最新结论见 `results/real-reference-1197-20261202/FOLLOWUP.md`，之前合成实验和旧blocked文件是当时基线记录，不表示最新输入仍不可用。

## B 反馈修复与跨组联调（2026-12-04）

见 [DIVERSITY-HANDOFF.md](DIVERSITY-HANDOFF.md)。无解时新增预算无关的配料候选计数；在食堂/供应/排除/口味范围内，若不考虑价格仍没有明确满足食材排除的菜，警告提高预算不能补足未知配料。已确认安全但超预算的菜存在时，不给出这种绝对结论。A 会提前过滤部分参考菜单，C 接到空列表时不能恢复被剔除原因；需 A/D 根据完整菜单或过滤统计向用户说明。未修改其他组文件。

## 预算优先产品验收

`python -m services.api.optimization.budget_experiments --out test-results/budget-new --baseline services/api/optimization/results/budget-first-20261204/pr24-solver.py --repeat 3`

保存独立可行总价审计、15/20/30 元对照、两后端五轮记录、原样 HTTP 与受控转发 HTTP 的差异。输出目录不得已存在。严格未知配料不放宽，称重价格不转换；只认显式 required_ids 为硬保留，previous_ids 是价格等优时的提示。A/D 批准并接入会话字段之前，不能声称网页轮换完成。
