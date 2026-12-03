# BM25 知识库最终复核

复核日期：2026-12-03（Asia/Shanghai）

范围：只复核现有 11 条 `rag_snippets.json`，不新增知识主题，不保存第三方全文。

## 结论

正式进入 BM25 的片段为 9 条：

| ID | 主题 | 使用范围 |
|---|---|---|
| `KB-DIET-001` | 食物多样与合理搭配 | 一般膳食教育 |
| `KB-DIET-002` | 蔬菜水果建议 | 一般成人膳食教育，不生成个人处方 |
| `KB-DIET-003` | 规律进餐与饮水 | 一般生活习惯教育 |
| `KB-DIET-004` | 健康饮食四项原则 | 一般健康教育 |
| `KB-DIET-005` | 少加工、低游离糖和低钠 | 一般食物选择 |
| `KB-SPORT-001` | 成人身体活动参考 | 一般活动教育，不推算单次运动消耗 |
| `KB-SPORT-002` | 蛋白质需求与个体差异 | 一般运动营养教育，不直接给出个人克数 |
| `KB-SAFETY-001` | 食品安全五要点 | 一般食品处理教育 |
| `KB-SAFETY-002` | 食品安全共同责任 | 一般食品安全教育，不评价具体食堂实时风险 |

以下 2 条不进入本轮 BM25：

- `KB-COMP-001`：USDA FoodData Central 未取得可核验内容。
- `KB-ALLERGEN-001`：只核验了 Codex 门户入口，未核验具体条款。

## 本轮来源证据

2026-12-03 直接访问公开页面，结果如下：

| 来源 | HTTP | 页面日期 | 当前页面 SHA-256 |
|---|---:|---|---|
| 中国营养学会膳食指南 2022，HTTP 入口 | 200 | 2022-04-26 | `498AD027FE42FA0B82CF36F9004F1AC3B6548FFFC52F136FD59B645119FFB0FA` |
| WHO Healthy diet | 200 | 2026-01-26 | `7D9A7B5AE0EB9BE91B92EFECEF62A1833E5A39D1F241D733ECDB31B6327D5436` |
| WHO Physical activity | 200 | 2026-11-04 | `204CF6673719E97B61441F4E5C4CEAFC4E609209B2A144F47D20D0091D601414` |
| WHO Food safety | 200 | 2026-06-04 | `05E53A52AFAB73A6B46BB0BC17ED20A44EF991FDB2BD0241F0DA4840C8A30E0F` |
| WHO Five keys to safer food | 200 | 未公开 | `46EE2EA62EF33BD945BC3D5C7ABA2385EEC02171E20C9A797EB03F38BC5D332D` |

中国营养学会页面当前 HTTPS 仍出现证书主体异常，因此通过 HTTP 入口复核；页面
哈希与 2026-12-01 记录一致。该访问限制必须在引用元数据中保留。

## 摘要核对

- 中国营养学会页面确认了“每天12种以上、每周25种以上”、蔬菜不少于300g、
  水果200至350g、规律三餐和少量多次饮水。
- WHO Healthy diet 确认 adequacy、balance、moderation、diversity，以及
  minimally processed、free sugars、sodium、10%至15%蛋白质等表述。
- WHO Physical activity 确认成人每周至少150分钟中等强度身体活动的一般参考。
- WHO Food safety 和 Five keys 确认五项食品安全关键及共同责任边界。

## 使用限制

- 这些片段仅用于一般健康教育与校园饮食决策。
- 不得生成疾病诊断、治疗、减重处方或过敏绝对安全承诺。
- 菜单配料、份量、生熟状态和营养值未知时保持未知。
- 本轮是 E 组 AI 辅助的技术与来源复核，不是营养专业人员审批。
