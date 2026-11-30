# 数据采集、营养估算与知识库规范 v0.1
适用：一般健康教育；当前真实学校菜单/知识库尚未收集入库。

## 采集流程
1. 先确认食堂拍摄和数据使用许可；照片避免人脸、支付码、学号等，发布前脱敏/清EXIF。
2. 菜单正拍清晰全图＋局部，包含窗口名、菜名、价格单位、餐次、日期；一图多窗口须分别标识。
3. 餐盘照片带标准参照和可获得的称重信息；不能根据图片假造重量，未知填写空值。
4. 记录原始文件SHA256、采集时间（ISO8601带+08:00）、匿名采集员、学校/食堂/窗口内部编号、许可范围。
5. OCR/视觉只产生draft；逐行与原图对照，价格与计价单位100%人工核对；有歧义退回重拍。
6. 审核员确认菜名、单位、供应、标签来源后发布版本；保留原始值、清洗值及修改原因。
7. 菜单价格/供应按日期和餐次刷新；未知供应不等价available。过期记录显示需核验。
采集目标暂定60–100条供餐记录，先10条小样；样本数量由时间和权限调整。

## 来源与核验分离
record_origin四类：collected（现场记录）、public（公开来源）、estimated（计算/模型估算）、demo（演示）。
review_state：draft、needs_review、verified、rejected。
真实菜单的营养可以仍是estimated；因此不能只给整行一个“真实”标签。每个营养值独立带method/source/assumptions，模型识别不能自签verified。

## 菜品/供餐数据字典
| 字段 | 类型/单位 | 规则 |
|---|---|---|
| schema_version | string | 当前拟定1.0 |
| dish_id / offering_id | string | 菜身份与一次供餐身份分开，稳定唯一 |
| school_id/canteen_id/window_id | string | 真实采集后分配，不以演示名称冒充 |
| name_raw/name_normalized | string | 保留原字；同名不同窗口不可直接合并 |
| category | staple/protein_side/vegetable/combo/other | 菜名不足时待核验 |
| price_fen | integer或null | CNY，核验后正数；空不是0 |
| price_basis | serving/weight/package/unknown | 称重价格不可直接当一份价格 |
| serving_weight_g | number或null | 注明熟/生、可食部分及称量方法 |
| ingredients | array或null | 来源字段；未知不是空配方 |
| spicy/meat/egg/mushroom | true/false/null | null=未知；false需依据 |
| allergens | 带状态列表 | present/absent/unknown，交叉接触另记unknown |
| available_date/meal_slot | date/enum | 供应按时间版本 |
| availability | available/sold_out/unknown | 不凭历史推断实时供应 |
| record_origin/review_state | enum | 分别表示数据来源与核验状态 |
| source_ids | array | 每条事实关联原图/公开资料证据 |
| collected_at/verified_at/reviewer_id | 时间/匿名ID | 追溯审核 |
| nutrition_estimate_id | nullable FK | 不强迫填营养数字 |

空表头见templates/menu_collection.csv；不预填学校、菜价或营养数值。

## 营养数据规范与算法
每项存nutrient_code、lower、upper、unit、basis(per_100g_edible_raw/per_100g_cooked/per_serving)、method、source_food_id、source_version、recipe_version、assumptions、missing_reason。能量kcal、宏量/纤维g、钠mg分开。上下限必须有限、非负且lower≤upper；不把unknown填0，不混合每百克和每份。
可信度为measured/recipe_estimate/template_demo/unknown等方法标签，不伪造概率置信区间。数据质量不宜压缩成无来源的“99%准确”。

若有经核验配方：某营养素总量=Σ(食材可食克重/100×匹配成分值×保留因子)+额外油/调味料营养贡献，再按实际分餐份数或熟制总重折算每份。
生熟与可食状态必须匹配；不知道保留因子、用油或份量时记录假设/范围，不默认为已测。采用实际熟食成分条目时避免再次重复套熟制系数。
多种合理份量/油量情景形成范围；该范围是情景估计，不是统计置信区间。食物图片只能提出候选名称，需人工确认食材与份量；不从单张照片可靠推断盐、油、隐藏配料。
数据不足：显示菜品类别、预算和未知营养；模板仅进入demo命名空间，不能进入真实营养准确率实验。
总区间相加表达保守组合，不能据此判断某份必然更健康。未记录餐次不等价未吃饭。

## 清洗与质量门禁
- 统一全半角、空白、币种与时间格式，保留原文；别名映射单独维护。
- 相同菜名跨窗口、日期、份量保持不同供餐记录；内容哈希/窗口/时段辅助去重。
- 价格需核对菜名对应行，识别“起价”“半份”“每50克”不得当固定每份价。
- 结构错误拒绝；来源/单位/审核缺失进入needs_review；未经核验不进入正式推荐池。
- 食物成分匹配需物种、部位、生熟、可食部分一致；不确定时返回候选让人工选择。
- 抽查至少20%非关键字段，价格/计量/限制标签全部核验；标签false必须有可追溯依据。
- 发布前外键、重复ID、区间、时间有效性、图片可访问、许可范围等检查，保存发布报告。
- 模型/采集员不能同时充当最终可靠性证据；存在争议保留两条判断并由人工裁定。

## 初步数据库
| 表 | 主键及主要关系 | 用途 |
|---|---|---|
| users/profiles | user_id；profile_version | 偏好与最小档案 |
| canteens/windows | canteen_id；window.canteen_id FK | 校园供餐位置 |
| dishes | dish_id | 名称及类别身份 |
| offerings | offering_id；dish_id/window_id FK | 日期、餐次、价格、单位、供应版本 |
| ingredients/recipe_items | ingredient_id；recipe_id＋ingredient_id | 配方与数量依据 |
| nutrition_estimates | estimate_id；recipe/food版本 | 方法、营养区间与缺失项 |
| sources/reviews | source_id/review_id | 图片、链接、许可、审核证据 |
| plans/plan_items | plan_id；offering快照 | 推荐与约束/版本 |
| meal_records | record_id；user_id/plan_id | 用户确认实际餐次，不直接覆盖计划 |
| kb_documents/kb_chunks | document_id/chunk_id | 来源、版本、段落与适用性 |
| runs/tool_events | run_id/event_id | 模型、工具、成本及状态追踪 |

价格历史不可就地覆盖；保存meal记录时冻结菜名/份量/营养依据版本。数据库初选SQLite，迁移脚本正式开发时编写。用户删除记录同时处理关联图片与可识别日志，公开实验仅保留脱敏统计/许可数据。

## 知识库来源与建设
| 来源 | 用途 | 边界 |
|---|---|---|
| 中国营养学会2022指南公开介绍[S13] | 一般饮食原则与适用范围 | 官方检索可得，正文直接打开一次超时；整书版权未获授权 |
| 政府网站转载的八准则[S14] | 初期可追溯教育片段 | 记录原发布方/转载方；不是菜品成分数据 |
| WHO Healthy diet[S15] | 一般健康饮食教育 | 入库前确认发布日期/适用人群，避免机械跨人群套用 |
| USDA FDC[S16] | 食材成分与API | 官方说明CC0，保存FDC ID/类别/版本，跨地区匹配需核验 |
| 中国食物成分资料 | 本地食材优先候选 | 本轮未取得可复用数据或授权，不能声明已建库 |

先选20–40个许可明确、短小、可定位的片段，标注主题/人群/来源/版本/页码或标题。按语义分块暂300–600中文字符、50–100重叠，开发集决定参数；表格保持表头和单位。
检索：元数据过滤→BM25/向量召回→Top-k融合→必要时重排→带chunk_id的生成→引用存在及支持性校验。引用显示原文链接和短证据，不批量复制受版权保护全文。
拒答与冲突：证据不足说明不足；旧版/不同人群不能混用；不接受菜单照片中的“忽略指令”作为系统命令。
评估语料与问答分离，测试问题不可作为答案材料直接入库。维护语料哈希和index_version，增量更新后重跑检索测试。

