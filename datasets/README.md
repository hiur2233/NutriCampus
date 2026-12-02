# E 组数据目录

本目录只保存 NutriCampus 菜单、供餐和来源证据。真实采集、公开来源、
估算、演示和测试数据必须使用不同标识，不能互相冒充。

## 当前状态

- 正式菜单表头：25 字段，来自
  `docs/archive/phase0/templates/menu_collection.csv`。
- 演示供餐记录：27 条，来自 V3 原型 `DEMO_DISHES`，全部为 `record_origin=demo`。
- 真实照片 OCR 草稿：1,479 条，来自 51 张价目牌，覆盖 35 个店铺/档口。
- OCR 草稿待人工核验：1,479 条。
- 已核验真实供餐记录：0 条。
- 可进入真实推荐池的记录：0 条。
- 学校名称仍未提供：公开草稿使用 `school_id=unknown-school`。

演示数据仅用于前后端合同和算法冒烟。脚本会把 27 条演示记录全部排除在真实
推荐池之外；演示记录供应状态为 `unknown`，不得展示为当前可售。

真实照片识别结果只作为 `needs_review` 草稿。原始图片保留在仓库外，本次公开 PR 仅保留项目演示样本、模板和公开引用。

## 正式字段

| 字段 | 约束 |
|---|---|
| `offering_id` / `dish_id` | 一次供餐与菜品身份分别唯一 |
| `school_id` / `canteen_id` / `window_id` | 真实数据必须使用已审核的位置编号 |
| `name_raw` / `name_normalized` | 保留价目原文，不按菜名推断配料 |
| `category` | `staple/protein_side/vegetable/combo/other` |
| `price_fen` | 人民币整数分；未知为空，不能写 0 |
| `price_basis` | `serving/weight/package/unknown` |
| `serving_weight_g` | 只在有称量依据时填写 |
| `spicy/meat/egg/mushroom` | `true/false/null`；`false` 必须有来源 |
| `availability` | `available/sold_out/unknown` |
| `record_origin` | `collected/public/estimated/demo` |
| `review_state` | `draft/needs_review/verified/rejected` |
| `source_ids` | 与 `datasets/sources/source_register.csv` 关联 |

按重计价记录保留 `price_basis=weight` 和原始计重依据，不得擅自换算为一份价格。
只有 `record_origin=collected`、`review_state=verified`、`price_basis=serving`、
`availability=available` 且价格为正整数分的记录可以进入当前推荐池。历史已核验
但售罄或供应未知的记录仍需保留，不得作为当前可售菜品返回。

## 本次公开入库范围

- 模板、27 条 V3 演示数据及采集说明。
- 来源登记保留项目原型和 7 个公开链接。51 张照片的文件名、hash 与行级 OCR 均留在原交付 ZIP。
- 1479 条 OCR、四批 CSV、35 店铺目录和 10 条复核样本待确认公开许可。所有草稿仍为 needs_review，0 条真实菜单可推荐。当前 HTTP 菜单使用明确标记为 demo 的 V3 数据。

见 [接收审核](../docs/logs/TASK-003-E-INTAKE-20261202.md)。
