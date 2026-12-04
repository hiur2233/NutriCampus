# fix(TASK-010): 保留省钱餐盘并提供不同预算搭配

家和堂预算从 5 元提高到 30 元时，旧排序仍返回三个 5 元餐盘。本次保留首选的原目标，调整备选的同名差异度与预算软档位，并修复会提前丢弃较贵候选的缩减规则。1197 条校园参考菜单实测现返回 5、17、22 元；每盘独立校验，未知肉蛋标签及营养保持未知。

仅修改 C 的 optimization、tests/optimization、docs/evidence/C 与 TASK-010 日志。基线 main 0e2bf9e，独立分支 task/TASK-010-diverse-plans。

验证：C 96 项（95 通过/1 跳过），后端 34 通过；参考数据 before/after 120 次全部完成、216 盘零违规；TASK-006 两优化变体各 24/24、15/15 首选目标一致。六规模新回归 96 次有 25 次超时（枚举 21/CP 4），216 返回盘零违规；完整保留初稿失败、超时、源码哈希和曲线，不将合成结果解释为真实供餐性能。

配料全未知引起的“不吃肉/蛋”无解不是提高预算可修复。需 E 核验一批完整餐盘标签；需 D/A 合入正确无解提示并保留 A 预过滤原因，C 不修改其代码。B 对 degraded 可行解转发、Windows 与人工核验供餐仍待联调。

证据：services/api/optimization/results/diversity-20261204/、docs/evidence/C/TASK-010.jsonl。详见 services/api/optimization/DIVERSITY-HANDOFF.md。未调用付费模型；未额外加载 Skill 或开发子 Agent。请 A 审核后合并。
