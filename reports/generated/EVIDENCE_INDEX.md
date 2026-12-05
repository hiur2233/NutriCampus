# 开发证据索引

本次归档共校验 **318 条唯一证据事件**。组内事件数包括实际开发、实验、测试和有明确状态的失败及计划记录。

| 组别 | 唯一事件 | 已登记证据 |
|---|---:|---|
| A | 106 | [项目与系统集成](../../docs/evidence/A) |
| B | 61 | [模型、Agent 与 RAG](../../docs/evidence/B) |
| C | 68 | [约束优化与算法实验](../../docs/evidence/C) |
| D | 56 | [前端与浏览器验收](../../docs/evidence/D) |
| E | 27 | [菜单数据、知识库与实验题集](../../docs/evidence/E) |

[开发贡献与提示词索引](../delivery/CONTRIBUTIONS.md) · [截图与答辩素材索引](../delivery/INDEX.md) · [模型与数据审计](../delivery/AUDIT.md)

逐条索引包含历史执行说明和来源字段，可在拥有适当访问权限的环境中使用以下命令重新生成。统计输入对应归档提交 `1c51c7010baf1ec39831b7fae4a671c10ae7f0ae`。

```powershell
python scripts/validate_evidence.py
python scripts/summarize_evidence.py --out audit-evidence-output
```
