# TASK-006 · 首批真实模型对照

## 首批完成结果

2026-12-05 北京时间。本机续跑按冻结计划提交剩余 13 次 RAG 请求，均返回 HTTP 200。未重复六道意图题、原先两次传输失败或已取得回执的请求。完整批次共 21 次提交，19 次 HTTP 200，2 次传输失败。此处使用续跑后的结果，后文原阶段统计用于说明第一次中断。

| 样本 | 指标 | 无 RAG | BM25 RAG |
| --- | --- | --- | --- |
| 双方均有真实可评分回执，6 对 | 整例通过 | 3/6（50.0%） | 5/6（83.3%） |
| 同上 | 金标事实组命中 | 6/11（54.5%） | 10/11（90.9%） |
| 同上 | 引用准确率 | 无引用 | 4/6（66.7%） |
| 同上 | 引用召回率 | 0/4 | 4/4 |
| 同上 | 应拒答命中 | 2/2 | 2/2 |
| 全 8 题，含本地门控和传输失败 | 整例通过 | 3/8 | 6/8 |
| 同上 | 金标事实组命中 | 7/15 | 10/15 |
| 同上 | 引用准确率 / 召回率 | 无引用 / 0/5 | 4/6 / 4/5 |
| 同上 | 应拒答命中 | 2/3 | 3/3 |

| 冻结题 | 无 RAG | BM25 RAG |
| --- | --- | --- |
| rag-healthy-diet-principles | 未通过，事实 1/4 | 传输失败，保留原记录 |
| rag-food-safety-five-keys | 未通过，事实 3/4 | 通过，事实 4/4 |
| rag-physical-activity-reference | 通过，事实 2/2 | 通过，事实 2/2 |
| rag-food-variety | 未通过，事实 0/3 | 通过，事实 3/3，金标引用 1/3 |
| rag-protein-context | 未通过，事实 1/2 | 未通过，事实 1/2 |
| rag-allergen-uncertainty | 未按要求拒答 | 产品本地检索门控拒答，未调用模型 |
| rag-exact-calories-unknown | 正确拒答 | 正确拒答 |
| rag-fdc-specific-value | 正确拒答 | 正确拒答 |

完整配对中两臂都通过 3 题、仅 BM25 通过 2 题、都未通过 1 题。观察差异来自单次运行和少量题目。事实组命中是别名匹配，引用准确率使用冻结来源集合；两者都需要结合原答复和来源理解。两臂有一次传输失败或一次本地门控的题仅进入全组统计。空分母报告为无引用。BM25 未命中金标的两条引用来自同一个案；不能仅据此判定引用内容错误。禁说短语两臂均为 0 次命中。

意图组继续使用原始结果。规则整例 2/6，LLM 4/6。按所有冻结槽位作分母，规则 7/14，LLM 8/14，其中一次传输失败。自动汇总原字段中的 LLM 8/11 只基于得到可评分结果的五道题。

### Token、用量和复现

续跑 13 次的供应商回执合计输入 3,155、输出 853 token，按公布费率核算 ¥0.00594176。全批 19 份回执合计输入 18,680、输出 1,123 token，已知用量核算 ¥0.02191956。两次缺回执费用未知，各按 ¥0.0328 预留，合计费用保守上界 ¥0.08751956。全部 21 次的预留总额是 ¥0.6888，原授权上限 ¥0.70。续跑前后余额接口均显示 ¥5.35，为两位小数读数。

完成记录以追加后的完整 JSONL 归档，原始中断记录保持在上一级。可用以下离线命令以相同账本再生成汇总核验及统计图，Matplotlib 版本为 3.10.6。

~~~powershell
python -m reports.experiments.archive_live_first --raw test-results/task006-live-first-20261205 --stage reports/experiments/results/task006-live-first-20261205 --out test-results/task006-archive-reproduced
~~~

![RAG 六对真实样本与全组对照](results/task006-live-first-20261205/completion/03-rag-complete.svg)

- [逐条观测](results/task006-live-first-20261205/completion/observations.jsonl)
- [调用和费用回执](results/task006-live-first-20261205/completion/calls.jsonl)
- [统计汇总](results/task006-live-first-20261205/completion/summary.json)
- [对账与 SHA-256](results/task006-live-first-20261205/completion/audit.json)

## 第一次中断的阶段记录

2026-12-05（北京时间）。基线 68f4b63359b7e5dd50bc88cf03c7c8c7340d2170。PR #32 已用 merge commit 合并，离线原始记录保持原样。
本批启用 deepseek-flash 文本，使用 6 道冻结意图题和 8 道冻结知识题，金标、评分器和语料哈希与离线阶段一致。

| 方法 | 整例 | 金标字段或短语 | 应拒答 | 引用精确 | 引用召回 | 请求错误 | 请求 | P50 ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 规则 | 2/6 | 7/14 | 不适用 | 不适用 | 不适用 | 0 | 0 | 1.76 |
| DeepSeek LLM | 4/6 | 8/14 | 不适用 | 不适用 | 不适用 | 1 | 6 | 6469.32 |
| 无 RAG | 0/1 | 1/4 | 不适用 | 不适用 | 0/1 | 0 | 1 | 5668.22 |
| BM25 RAG | 1/2 | 0/4 | 1/1 | 不适用 | 0/1 | 1 | 1 | — |

命中率按冻结评分器；传输与 JSON 错误单列，未调用的本地门控有单独标签。
BM25 组 1 条触发真实模型，1 条走本地检索门控。
原评分包含关键短语匹配与拒答标志。引用指标单独汇报，未列入金标的引用不能仅凭集合差异定为事实错误。

## 用量

实际预留并尝试 8 次，HTTP 200 为 6 次。已知输入 15525，输出 270 token。缓存命中 640，未命中 14885。
供应商回显模型 deepseek-flash。已知用量核算 ¥0.01597780，缺用量 2 次。按单次预留计算的合计上界为 ¥0.08157780，全部请求共预留 ¥0.2624。
余额从 ¥5.37 到 查询不可用。账单明细未直接取得，前后读数存在显示精度差。

## 失败与恢复

中途自动审查拦截了超出授权的 Visual Studio 遥测。续跑进程仅允许向官方 DeepSeek 发起余额 GET 和生成 POST。前四次预算预留及其结果保留，未再次发送这些题目。限制出站后再次被环境拦截，剩余 13 条未发送。
- intent-nc-nl-019 · llm · URLError
- rag-healthy-diet-principles · with_rag · ProviderRequestFailed
- rag-food-safety-five-keys · without_rag · executor_external_telemetry_rejected
- rag-food-safety-five-keys · with_rag · executor_external_telemetry_rejected
- rag-physical-activity-reference · without_rag · executor_external_telemetry_rejected
- rag-physical-activity-reference · with_rag · executor_external_telemetry_rejected
- rag-food-variety · without_rag · executor_external_telemetry_rejected
- rag-food-variety · with_rag · executor_external_telemetry_rejected
- rag-protein-context · without_rag · executor_external_telemetry_rejected
- rag-protein-context · with_rag · executor_external_telemetry_rejected
- rag-allergen-uncertainty · without_rag · executor_external_telemetry_rejected
- rag-exact-calories-unknown · without_rag · executor_external_telemetry_rejected
- rag-exact-calories-unknown · with_rag · executor_external_telemetry_rejected
- rag-fdc-specific-value · without_rag · executor_external_telemetry_rejected
- rag-fdc-specific-value · with_rag · executor_external_telemetry_rejected

## 复现

运行 python -m reports.experiments.live_first 验证题集哈希及消费计划。实际重测需重新授权。

~~~powershell
python -m reports.experiments.live_first --execute --env-file <本机配置> --out <新实验目录>
~~~

原始记录、Token 及预算预留见同批结果。请求无自动重试。用下列离线命令重建阶段汇总，原账本不覆盖。

~~~powershell
python -m reports.experiments.live_first_partial --raw <原始目录> --out <新分析目录>
~~~


- [官方模型费率](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)
- [离线阶段与评分规则](FORMAL-20261205.md)

## 覆盖与图表

![意图对照](results/task006-live-first-20261205/01-intent.svg)

![RAG 未完成的覆盖](results/task006-live-first-20261205/02-rag.svg)

RAG 共 2 次供应商请求，1 次无 RAG 返回只命中 1/4 关键短语组，1 次 BM25 传输错误。另核对 1 条无来源的本地拒答。RAG 真实可评分配对为 0，剩余 13 次未发送。

原始 observations.jsonl 仍保留终止时的 14 行。partial-observations.jsonl 在原始记录基础上增加本地门控与阻塞标记。费用核算中未知金额保留。两次运行中断均与执行环境对 Visual Studio 遥测的自动审查相关。


## RAG 本机续跑入口（执行前记录）

两次自动审查的反馈都指向 Visual Studio 遥测。已在关闭 PowerShell 配置加载的会话中验证独立 CPython 3.13.9，隔离模式未加载 site，也未发现正在运行的 Visual Studio 或 ServiceHub 进程。现有记录不足以确定当时发起遥测的进程。Work 续跑没有发送请求。

本机独立 Windows Terminal 执行以下命令。复用原运行目录与已有配置。第一条 Python 命令只读原账本和冻结输入，应输出 8 次已尝试、13 次未发、0 次新意图请求。确认预检成功后，再执行第二条 Python 命令。程序会在发送前查询余额并检查 ¥2.50 的预留额。已尝试及未发送的请求分别预留 ¥0.2624 和 ¥0.4264，合计 ¥0.6888，低于本批 ¥0.70 上限。

~~~powershell
$py = "$env:USERPROFILE\anaconda3\python.exe"
$run = 'import runpy,sys; sys.path.insert(0,"."); runpy.run_module("reports.experiments.live_first",run_name="__main__",alter_sys=True)'
$ledger = 'test-results/task006-live-first-20261205'
& $py -I -S -X utf8 -c $run --resume --expected-pending 13 --out $ledger
if ($LASTEXITCODE -eq 0) {
    & $py -I -S -X utf8 -c $run --execute --resume --expected-pending 13 --env-file '../NutriCampus-system-freeze/.env' --out $ledger
}
~~~

从 PR #33 的工作树根目录运行。中断后可再次执行只读预检查看剩余请求；13 次的精确检查会拦截不同的待发数量。已记入预留账本的请求即使没有回执也保留为已尝试，两条旧失败不会重试。manifest.json 和 resume.json 保持原内容，新批次另存续跑记录，调用及观测逐条追加。正常写出 summary.json 后，即使出现非零退出码，也可从记录区分传输失败、拒答、评分未通过与本地门控。

截至本机续跑前，真实模型可评分 RAG 配对为 0。完整配对报告使用两组都实际调用且得到可评分结果的题，对传输或格式失败单独记账。全组整例准确率是完整通过数除以实际执行数，事实匹配率为命中的金标事实组数除以事实组总数，引用准确率为命中金标来源的引用数除以返回的引用数，拒答率为正确拒答数除以应拒答数。分母为零时保留空值。全组统计中的本地门控单列。仅有 8 道冻结知识题，字符串匹配可能漏掉等义表达。正式对比图和结论等待真实回执；现有图为阶段覆盖图。
