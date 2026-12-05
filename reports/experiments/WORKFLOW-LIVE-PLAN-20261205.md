# TASK-006 · 单次 LLM 与 Agent 实调计划

状态为组长已授权，待本人 Windows 终端执行。工作流版本为 main e1085453c902de80511fab37025f3fee885e28db，含 PR #34 的 Review 降级。现有产品功能保持冻结。

## 题集、处理与指标

- 使用 E 组冻结 holdout_v1.json 的 14 道 workflow 题。SHA-256 为 4d56400fa446951f299141d8cd167693d982af9353a5bba7d6af10aa95a1d715。期望状态包含 11 道澄清、2 道有解、1 道无解。两臂都使用题内相同的 27 道演示菜单、原始提示词、用户文本与初始条件。各题的上轮快照随原题输入。
- 单次 LLM 组只执行直接生成。Agent 组执行 Supervisor，必要时使用本地 CP-SAT、独立约束校验和 Review。两臂一致使用官方 deepseek-flash 文本、关闭思考、JSON 输出、默认温度、单次 15 秒超时；固定一轮，保持原评分，无自动重试。
- 组别按任务成功率、结构有效性、候选约束或价格违规、误追问、延迟和 Token 对照。空餐盘不计入候选分母。单列 Review 失败与独立验过的保留餐盘，金标 ok 时降级仍按原严格状态记失分。已确认条件按冻结条件与金标排除项分别核验。两条有解题只有预置上轮快照，无法用来推断连续会话成功率。故意注入的错误只用于离线机制检查。

## 请求和费用

| 处理 | 预计生成请求 | 预留请求上限 |
| --- | --- | --- |
| 单次 LLM | 14 | 14 |
| Agent Supervisor | 14 | 14 |
| Agent Review | 2 | 14 |
| 合计 | 30 | 42 |

沿用阶段协议的 89,200 输入、5,300 输出 Token 估算。不考虑缓存命中时，官方空闲估算 ¥0.1104，高峰估算 ¥0.2208。每次预留输入 10,000、输出最多 1,600 Token。采用最高 ¥2/百万输入和 ¥8/百万输出预算，单次预留 ¥0.0328，42 次预留 ¥1.3776，申请总预算上限 ¥1.38。

每次发送前记账并校验额度，达到次数或金额上限就停止。真实运行前确认授权并重新检查费率、余额与 ¥2.50 预留线。最近余额记录为 2026-12-05 01:53 北京时间的 ¥5.35。本机续跑模式已经验证，旧模型请求不重复执行。

[DeepSeek 模型及价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)

## 离线验证

隔离 Python 3.13.9 在 Windows 载入合并后的代码，用模型替身执行冻结的 28 个处理组，禁止建立网络连接。直接生成、Supervisor 和 Review 的替身调用依次为 14、14、2，最大提示词与数据内容合计 8335 UTF-8 字节。实际 CP-SAT 被调用 5 次，其中两次生成单次模型组的离线夹具，三次属于 Agent 路径。为 workflow-nc-nl-050 注入不合格的 Review 后，保留 3 个经检验的候选，约束违规为 0；原金标 ok 的严格通过仍为 false。替身输出没有纳入正式模型分数。

## 在本人 Windows 终端执行

组长授权 `deepseek-flash` 文本最多 42 次、总额 ¥1.38，并保留余额 ¥2.50。Work 的出站配置无法发起该实验，请在本人 Windows Terminal 的 PowerShell 中从该工作树运行。第一条 Python 命令核对 Git 中的产品代码、题集哈希和 CP-SAT 依赖，不查询账户，也不发送模型请求。第二条先查询实际余额，余额至少 ¥3.88 才启动批次。

~~~powershell
Set-Location -LiteralPath 'D:\虚拟C盘\学习\人工智能\NutriCampus-final-acceptance'
$py = "$env:USERPROFILE\anaconda3\python.exe"
$entry = "import runpy,sys; from pathlib import Path; sys.path[0:0]=['.',str(Path(sys.base_prefix)/'Lib'/'site-packages')]; runpy.run_module('reports.experiments.live_workflow',run_name='__main__',alter_sys=True)"
& $py -I -S -X utf8 -c $entry
if ($LASTEXITCODE -eq 0) {
    & $py -I -S -X utf8 -c $entry --execute --env-file '../NutriCampus-system-freeze/.env'
}
~~~

输出目录固定为 test-results/task006-live-workflow-20261205。已有目录时执行入口拒绝启动新批次。如果中断，保留现有目录和账本。每次生成请求在发送前记录在 reservations.jsonl。完成时还会写入 manifest.json、calls.jsonl、observations.jsonl 和 summary.json。非零退出码也可能只表示存在实验失分，或仍有阻塞题。只需整理结果文件及账本即可复核。

Windows 离线完整回归以模型替身核对 28 个处理组。30 次模拟请求中注入一次 Review HTTP 500，核对真实 CP-SAT 的三次调用及保留的三套餐盘。单独注入 401 后停止计费调用，第 43 次请求也被本地拒绝。上述回归不联网。
