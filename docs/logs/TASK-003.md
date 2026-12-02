# TASK-003 开发日志

成员：E

分支名称：`task/TASK-003-menu-data`。当前工作区从 GitHub 归档建立，没有可用的
clone 历史和写权限，因此尚未创建远端分支或 PR。

原始基线：`main@bf2687dd9a871eeccdccd7e07aacc1068a4b8e15`，2026-12-01。

2026-12-02 最新基线：`main@7e684c9955889f8fac080aaa835ec8a5dcc5a0ca`。

## 已读取资料

- `README.md`
- `AI_START_HERE.md`
- `AGENTS.md`
- `TASKS.md`
- `PROJECT_STATUS.md`
- `contracts/API.md`
- `contracts/mock.json`
- `taskpacks/E-DATA.md`
- 用户附件 `E-DATA.md`
- 用户附件 `AI-DEVELOPMENT-RECORD.md`
- `docs/archive/phase0/templates/menu_collection.csv`
- `docs/archive/phase0/docs/DATA_SPECIFICATION.md`
- `reports/experiments/README.md`
- `prompts/AI-DEVELOPMENT-RECORD.md`
- `docs/evidence/schema.json`

## 最新 main 核对

2026-12-02 通过 GitHub REST 读取最新 main 和仓库状态：

- 最新 main：`7e684c9955889f8fac080aaa835ec8a5dcc5a0ca`。
- 开放 PR：#9、#10、#11，分别属于 B/C/D，均不修改 E 组路径。
- 独立 Issue：0。
- Actions：14 次运行，成功 14 次，失败 0。
- 本地从当前 main 归档重建快照；由于工作区没有 Git 历史，尚未创建远端分支或 PR。

项目仓库当前没有提供学校、校区、食堂或采集许可，Phase 0 清单也把学校及采集
许可列为待确认项。真实供餐记录因此保持为 0 条，没有使用“一食堂/二食堂”
演示名称冒充真实数据。

## 实际完成

1. 将 V3 原型 27 条 `DEMO_DISHES` 转换为正式 25 字段菜单结构。
2. 所有演示记录使用：
   - `school_id=demo-school`
   - `record_origin=demo`
   - `review_state=draft`
   - `availability=unknown`
   - `source_ids=SRC-PROTOTYPE-V3`
3. 生成 CSV、完整 JSON 和 API 演示投影；演示投影全部 `origin=demo`、
   `available=false`，真实推荐池资格为 0。
4. 建立正式空模板，禁止预填学校、价格或虚构真实记录。
5. 建立 8 条来源登记，登记原型、公开指南、页面及访问限制。
6. 建立真实菜单采集、单位、未知值、人工核验和推荐池资格流程。
7. 建立数据验证器，检查 25 字段、唯一 ID、整数分价格、来源外键、演示边界、
   按重单位和真实核验字段。
8. 增加 6 个内置反例自测：重复供餐、伪造演示已核验、按重价格冒充固定价、
   已核验记录缺审核人、售罄记录冒充可推荐、合法固定份价资格。

## 修改文件

- `datasets/README.md`
- `datasets/menus/menu_collection_template.csv`
- `datasets/menus/menu_collection_demo_27.csv`
- `datasets/menus/menu_collection_demo_27.json`
- `datasets/menus/REAL_MENU_CAPTURE_KIT.md`
- `datasets/menus/menu_collection_canteen_ocr_20261202.csv`
- `datasets/menus/menu_collection_canteen_ocr_20261202.json`
- `datasets/menus/menu_collection_canteen_review10_20261202.csv`
- `datasets/menus/HUMAN_REVIEW_10_20261202.md`
- `datasets/menus/canteen_shop_catalog_20261202.csv`
- `datasets/menus/OCR_QUALITY_REPORT_20261202.md`
- `datasets/menus/ocr_batches_20261202/`
- `datasets/sources/source_register.csv`
- `datasets/sources/canteen_photo_index_20261202.csv`
- `experiments/cases/README.md`
- `experiments/cases/recommendation_cases_50.jsonl`
- `experiments/cases/validate_artifacts.mjs`
- `docs/logs/TASK-003.md`
- `docs/evidence/E/TASK-003.jsonl`

## 数据边界

- 演示供餐记录：27 条。
- 真实价目牌 OCR 草稿：1,479 条。
- 原始图片：51 张，仅本地处理，未提交公开仓库。
- 已核验真实菜单：0 条。
- 可进入真实推荐池：0 条。
- 营养值和份量：演示记录全部未知。
- 来源许可：原型属于项目仓库；真实校园菜单许可仍待确认。

## AI 与工具

- 平台：Codex 桌面端。
- 模型版本：运行环境未暴露可核验的模型标识，记录为 `null`。
- Skills：检查了本地可用 Skills；没有 test-driven-development 或
  systematic-debugging，Spreadsheets Skill 面向工作簿交付，不适用于本仓库 CSV
  测试夹具，因此未调用或安装外部 Skill。
- 开发子 Agent：创建只读审查 Agent `e_data_reviewer2`，检查正式题集、证据和
  文件所有权；其 P1/P2/P3 意见已用于修正默认槽位、多轮状态、结果基线和验证器。
  菜单图片识别共尝试 10 个子 Agent，其中 5 个因上下文未送达或 413 失败，拆分后
  5 个成功完成 51 张图片。
- 实际工具：原生终端、PowerShell、Node.js 24.21.0、Python 3.13.9、
  GitHub REST API、`curl.exe`、Windows.Media.Ocr 简体中文 OCR。
- 关键提示词：用户附件要求继承已有成果、严格使用正式菜单表头、未知值保持未知、
  记录 AI 使用证据。

## 测试

初步运行：

```powershell
node experiments/cases/validate_artifacts.mjs
```

结果：字段检查通过，但因两个结构化证据文件尚未创建而退出 `1`。

反例自测：

```powershell
node experiments/cases/validate_artifacts.mjs --self-test
```

结果：5/5 早期反例与资格规则通过；整体命令仍因上述证据文件缺失退出 `1`。

最终命令与结果在补齐证据后执行并记录于本文件末尾。

## 未验证项

- 学校名称仍未知，`school_id=unknown-school` 仅为内部草稿。
- 10 条固定价样本仍需组员人工确认；确认前不能改为 `verified`。
- 未进行组员人工价格核验。
- 未调用推荐 HTTP 接口；E 组数据尚未由 A 导入正式 SQLite。
- 未创建 GitHub 远端分支或 PR。

## 2026-12-02 补充完成

1. 27 条 V3 演示供餐迁移到当前 main 的正式 25 字段 CSV/JSON。
2. 真实菜单仍为 0 条；没有学校、采集许可和价目原件，不伪造 10 条小样。
3. 正式空模板、来源登记、采集/核验流程和推荐池资格门禁保留。
4. 推荐池资格明确要求 `availability=available`；已核验但售罄或未知的记录不得
   作为当前推荐返回。
5. 新增集成验证：演示菜单被 A 的正式导入器拒绝；结构完整的单条已核验固定
   份价记录被接受。
6. DeepSeek `/models` 端点实测 HTTP 200，返回 2 个模型；未调用生成接口。
7. 读取用户提供的 `餐食数据.zip`，共 51 张菜单价目牌：养贤府 28 张、
   家和堂一楼 10 张、家和堂三楼 13 张。
8. 使用 Windows 简体中文 OCR 对 51 张图生成初稿，共 2,489 行文本、0 个识别
   错误；该初稿只用于辅助观察，不直接作为菜单事实。
9. 使用开发子 Agent 分组逐图识别。整目录任务出现 5 次上下文或 413 交付失败，
   拆分后由 5 个有效子 Agent 完成全部 51 张图片；失败尝试不冒充成果。
10. 合并同店分页菜单，按“食堂+楼层+店名+规范化菜名+价格+套餐规格”去重：
    原始 1,498 条，删除 19 条完全重复，保留 1,479 条。
11. 覆盖 35 个店铺/档口；价格未知或区间价 5 条，按重计价 20 条，套餐固定价
    511 条，带低/中置信、反光或小字标记的原始记录 204 条。
12. 所有记录使用 `record_origin=collected`、`review_state=needs_review`；
    不根据菜名推断配料、辣度、过敏原或营养。
13. 生成 51 张图片的来源索引和 SHA-256；原始图片不复制到公开仓库。
14. 生成 10 条清晰固定价人工复核样本，以及 4 个每批不超过 500 条的导入草稿。

## 最终验收

2026-12-01T16:49:36+08:00 使用 PowerShell 执行：

```powershell
node experiments/cases/validate_artifacts.mjs
node experiments/cases/validate_artifacts.mjs --self-test
python -m unittest discover -s tests/backend -p "test*.py" -v
python scripts/validate_evidence.py
python experiments/cases/validate_formal_cases.py
python -m reports.experiments.run --cases experiments/cases/runtime_holdout_v1.json --out experiments/cases/results/runtime-holdout-20261202-v2 --repeat 3
python -m reports.experiments.run --cases experiments/cases/holdout_v1.json --out experiments/cases/results/nl-holdout-blocked-20261202-v2 --repeat 1
```

结果：

- 正式数据验证：通过，退出码 `0`。
- 反例自测：通过，6/6。
- 项目现有后端回归：首次 11/11 通过；另一次复跑在 413 大请求用例出现
  `WinError 10053` 连接中止。该用例单独连续运行 3/3 通过，完整后端套件再次
  运行 11/11 通过。
- E 组结构化证据最终 13 条，统一证据校验通过，12 份临时汇总报告生成成功。
- 2026-12-02 当前 main 后端回归：26/26 通过。
- 正式实验运行集：39 个已测记录全部通过，其中枚举 24/24、本地 HTTP 15/15；
  87 个缺少 B/C 适配器的记录保持 blocked。
- 冻结自然语言集：6 条意图和 14 条工作流共 20 条题，40 个变体全部因适配器
  尚未合并而 blocked，没有伪造通过率。
- 补齐本轮事件后，统一证据校验共 64 条事件通过。

验证结果说明：27 条演示记录、0 条真实记录、0 条推荐池记录；8 个来源、
11 条知识片段、50 条未运行测试样例。自动验证不能替代真实菜单和营养人工审核。
后端 413 连接中止属于 A 组 HTTP 测试的残余非确定性风险，本轮未越权修改。

当前最终结构化证据条数以统一证据校验命令为准；新增测试与审查事件已记录在
`docs/evidence/E/`。

## 食堂照片 OCR 验证

- 51/51 张图片均在来源索引中，无零记录图片。
- 图片来源索引与来源登记表来源 ID 一一对应。
- 1,479 条草稿使用正式 25 字段；`offering_id` 唯一，无空来源。
- 价格分与可解析固定价原文一致性检查：0 个不匹配。
- 完全重复键：0 条。
- 4 个导入批次合计恰好 1,479 条，且每批不超过 500 条。
- 所有照片记录仍为 `needs_review`，A 的正式导入器正确拒绝整份未核验草稿。
- 10 条固定价复核样本位于 `menu_collection_canteen_review10_20261202.csv`。
