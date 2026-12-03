# TASK-010 第二阶段 · A/B/E 联调交接

**后续更新：**PR #13 已合并，逐行CSV已公开；实导1479→1197参考项。数据获取阻塞已解决。全部仍needs_review、供应未知，不是核验单餐。C已补固定订单单位兼容并实测完整1197输入；A的500门禁仍待其修改。详见 results/real-reference-1197-20261202/FOLLOWUP.md。下述“无行级快照”描述保留为6eda46d首次交接时的历史状态。

源码基线：main@6eda46d25267841e44fc7bb903e9fe45b42e2917。只修改C目录、测试、C事件和本人日志，不改A的导入/HTTP、B工作流、E数据或公共协议。

## 已核对的真实数据状态

E的1479条是OCR草稿数量，main中 datasets/README.md 与A接收日志标为0条人工核验、0条可进入核验推荐池；逐行OCR和新版ZIP尚未公开。A分支 task/TASK-008-campus-reference@613a1a3 正在建设校园参考模式，资料整理状态和真实供应未知分开；该分支也注明新版ZIP未落盘，因此1479不是本轮已可导入数量。

本轮不会把needs_review改成verified、把未知配料填false、或把未知供应改成真实可售。真实快照实验待A提供有授权的菜单与模式标识；目前完成合成规模适配及同版E合同题集回归。没有补造E原始记录。

## 给A的明确变更需求（建议，未修改A代码）

1. C导出 `services.api.optimization.MAX_DISHES=10000`。A待合并分支的 `campus_menu.C_OPTIMIZER_MAX_DISHES=500`、Integrations.plan 500门禁与提示、`reports/experiments/campus_reference.py` 的 blocked_size 仍会绕过/阻塞C。审核后同步为C能力值或删除重复500门禁；超过实际资源上限应明确错误或有界降级，不要无界穷举掩盖异常。
2. A原core单餐CSV最多500条，且每次import_menu是整快照替换，不能靠将1479条拆成三次导入就声称保存全量。A负责完整快照或独立校园库事务导入，C不改其代码。重复OCR的合并依据、异常价格、类别及package是否完整套餐由A/E溯源确定。
3. 对C始终传同一菜单快照，布尔available按A现有内部模块约定；公开参考模式的available:null不直接传C。C不会自行将reference_eligible当成真实供应。参考模式与核验单餐应分别标记，A继续把公开响应的未知供应还原，禁止真实/参考/演示菜单混用。
4. 当前固定份价/整套价直接用整数分；明确称重价格拒绝，不由C换算份量。分类由A/E明确给主食/配菜/蔬菜/套餐，不猜“面”“盖饭”就是完整套餐。
5. A服务可选择在进程内接受请求前调用C的warmup()加载依赖。C活动预算排除单独记录的冷导入，完整延迟仍保留；HTTP外层如需硬时限由A统一规定。不改变现有Result枚举；degraded可能带已校验可行方案，也可能为空，不等价于无解。
6. 请提供同版内部快照、模式、学校/食堂标识、原始/去重/可导入/可推荐数量、来源/公开许可及快照SHA。E的全1479候选只可作为规模标签，不能替代筛选后完整可导入规模。

现有main A接入+1479合成SQL/HTTP测试通过，明确查看cp_sat事件、检查无静默fallback。另在A参考分支隔离工作树中，只覆盖C文件运行兼容测试：原500门禁仍跳过C；仅测试时把A常量patch为10000后真实CP运行，未知配料仍无解。测试补丁不是已发布A变更，不声称当前A生产路径已解除500限制。A自有参考库回归同样实测，结果在本次verification输出。

## 给B的工具交接

C仍导出solve(payload,dishes)、validate_plan(ids,payload,dishes)，沿用接口目标。所有返回盘先通过C独立复核，再由A复核。连续换菜应累计excluded_ids，并将当前已选盘作为previous_ids；禁止为了无解而放宽预算或删除排除条件。

已用B已合并execute入口与本地模型替身测试两轮换菜，确认调用C且保留其余菜；低预算无解透传，不继续Review。没有发起DeepSeek或任何外部付费请求。

已发现B当前workflow.execute只接受ok/infeasible，C的degraded会进入通用错误，丢弃可行盘与具体超时提示。需要B在自己的PR中明确处理：保留硬条件；保留/解释经独立校验的超时可行盘，或在不展示候选时至少透传具体超时含义，不能写成已证明无解。C不修改B代码；回归用例明确记录这一尚未解决的兼容限制。

## TASK-006与运行时快照

A 的 CLI 保留 optimization:enumeration 为内置基线，不允许外部覆盖；因此官方回归只接入 C 的 CP-SAT，不能把其延迟与使用不同候选准备的 A 内置枚举作公平规模排名。大规模成对性能由 C scale_experiments 在两个后端完全相同筛选/缩减条件下记录；C 的 enum_evaluate 可供Python签名调用，不传给 A CLI。首次按双适配器命令执行得到配置错误（退出2、未生成结果），已据实际接口修正命令与配置，不修改 A 的框架。

使用E的runtime_holdout_v1.json可测试其中8条优化与5条HTTP合同夹具；待人审的8条RAG金标不能发布正式准确率，C不会接外部模型或运行RAG。自然语言20条holdout候选也需要E人审，与真实菜单快照性能实验分开。

```sh
python -m reports.experiments.run --cases experiments/cases/runtime_holdout_v1.json --adapter optimization:cp_sat=services.api.optimization.scale_experiments:cp_sat_evaluate --settings services/api/optimization/phase2-evaluation-settings.json --out test-results/task010-runtime --repeat 3
```

Windows需在A/E实机环境执行同样安装、测试和实验命令，记录Python/OR-Tools/系统/CPU与Git快照，不能把本轮Linux结果冒称Windows结果。A已有Windows第一阶段42/42记录仍为第一阶段，不覆盖本轮新源码。
