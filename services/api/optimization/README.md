# TASK-010 · C 组优化模块

基线：main `7e684c9955889f8fac080aaa835ec8a5dcc5a0ca`，公共合同 PR #2 已合并。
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

候选集为注入的至多 500 条供餐记录（与 A 的 CSV 导入上限一致），唯一供餐 ID。严格检查正整数分、布尔供应、可空布尔配料标签和来源；无效参数/菜单抛 `ValueError`，不报告无解。保持 A 的 `all` / `所有食堂` 兼容别名；合同标准不限值仍是空字符串。

对每条合格供餐记录建立二元变量 `x_i`；食堂二元变量 `y_c` 和餐盘模式变量 `t`。只包含以下二选一结构：

- `t=1`：主食、配菜、蔬菜各选一份；套餐不选。
- `t=0`：只选一份套餐。

每条记录最多一次；`sum(y_c)=1`、`x_i <= y_canteen(i)` 保证同一食堂。过滤并在独立校验器重新检查预算、允许食堂、供应 `is True`、排除 ID、明确不含配料标签 `is False`；未知标签不得满足明确排除。不辣要求每道菜明确非辣，想吃辣要求餐盘至少一道明确辣菜。未知 ID 不可成为结果。价格由权威菜单重新求和，不采用生成结果中的自报价。

首选方案最小化目标元组 `(-K, -G, P)`：K 为保留 `previous_ids` 的菜数（0..3），G 直接继承 A 的运动目标类别偏好（0..2），P 为整数分。strength 优先可辨识蛋白质来源配菜；activity 优先三类结构；balanced 加上谷薯类别线索。该分值是菜名/标签的教育性代理，不是实测营养量，也不构成个人营养达标目标。

CP-SAT 使用等价标量 `((3-K)*3+(2-G))*(budget_fen+1)+P`，上一层单位的权重大于下一层完整值域，不存在价格抵消保留度的情形。枚举按同一字典序比较。逐个求最多三个方案，添加完整二元赋值的 no-good 排除已返回方案；只有主目标相同时，优先减少与已选方案重叠。第 j 个备选将主目标乘以 `3*j+1` 再加重叠数（0..3*j），因此多样性不会覆盖原目标。枚举使用 ID 稳定打破最终平局；CP-SAT 在固定顺序、线程和种子下求解，同目标不同菜品不扣实验分。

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

两个后端的默认时限覆盖三方案搜索；计时从参数检查前开始。CP 模块冷导入、建模及结果复核会消耗时间，但并非可强制终止的硬实时限额；每次 CP 调用仅拿剩余时间，枚举循环检查 deadline。模块不向模型、网络或持久数据库发请求。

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
