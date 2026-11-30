# Skills 调研与使用规划
2026-11-30；“可用”“已读取”“已执行任务”“已安装外部版本”是不同状态。

## 当前环境实查
执行了本地与云端Skills目录查询（云端读取两页）。可发现documents、pdf、spreadsheets、presentations、computer-use、visualize、云端skill-creator等。目录查询对一个模板能力路径报告缺失警告，故不能把目录出现等价为其所有脚本运行成功。
本次交付Markdown，文档/PPT制作能力本轮未调用；没有生成PPT或Word成品。外部下表技能除另注明外均未在当前可发现列表出现，不能从以前“安装过”推断本轮可用。

## 外部推荐清单
| 名称 | 官方来源 | 用途/阶段 | 本轮状态 | 安装或使用方式 | 权限风险 |
|---|---|---|---|---|---|
| brainstorming | [obra/superpowers](https://github.com/obra/superpowers) | 需求澄清，Phase1 | 仓库README核验；未安装/调用 | 按仓库当前Codex插件说明或审查后导入目录 | 可能影响工作流/触发其他技能，需审查hooks |
| writing-plans | [目录](https://github.com/obra/superpowers/tree/main/skills/writing-plans) | 已批设计拆任务 | README核验；未安装 | 同上，固定commit | 计划可能要求越权命令，不照单执行 |
| test-driven-development | [目录](https://github.com/obra/superpowers/tree/main/skills/test-driven-development) | 求解/校验等核心逻辑 | README核验；未安装 | 同上；从故障用例到最小实现 | 脚本可写代码/测试；不删除用户原文件 |
| systematic-debugging | [原文](https://raw.githubusercontent.com/obra/superpowers/main/skills/systematic-debugging/SKILL.md) | 复现、定位根因，开发测试 | 原文已阅读调研；未安装使用工作流 | 审查目录与引用脚本后安装 | 日志泄密/任意执行；排除.env |
| verification-before-completion | [原文](https://raw.githubusercontent.com/obra/superpowers/main/skills/verification-before-completion/SKILL.md) | 交付前证据核验 | 原文已阅读调研；未安装调用 | 固定版本，配项目验收命令 | 防止“通过”与命令输出脱节 |
| frontend-design | [原文](https://raw.githubusercontent.com/anthropics/skills/main/skills/frontend-design/SKILL.md) | 视觉系统和组件，设计/实现 | 原文调研；当前未安装 | 审查Anthropic skills目录并按宿主支持导入 | 远程字体/图像许可、依赖下载 |
| webapp-testing | [原文](https://raw.githubusercontent.com/anthropics/skills/main/skills/webapp-testing/SKILL.md) | Playwright回归 | 原文调研；当前未安装 | 安装对应能力及浏览器，先读帮助 | 浏览器可带登录态；只用测试数据 |
| skill-creator | [Anthropic版本](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md) | 编写及评测专属Skills | 外部来源核验；环境另有云端work-skill-creator，未调用 | 当前优先用可用版本；外部版本需单独导入 | 写文件/测试执行；必须审核产物 |
| documents/pdf/presentations/spreadsheets | 当前环境能力；外部参考[Anthropic skills](https://github.com/anthropics/skills) | 课程报告、PPT、数据表，交付阶段 | 当前目录可发现，未做运行测试 | 需要对应产物时读取当前能力说明 | 文档宏/外部链接/版权；生成前检查输入 |

推荐少量使用：需求规划、UI、调试、核验；TDD用于有业务风险的领域逻辑，不为每次文案修改制造测试。
Superpowers README目前介绍Codex插件入口，实际本宿主是否提供该插件仍待安装时核验；不把网页安装命令当成本环境已可执行。没有执行npx/远程脚本、没有下载插件，也没有要求授权后才做筹备。

## 后续安装审批包
每次外部安装先给出具体用途、仓库URL、固定commit/tag、许可证、拟写入路径、命令、网络域名、脚本/hook审查、回滚方式及风险。用户决定后再安装；不要采用未审查的一键curl执行。模型API密钥不交给Skill配置/上传；Skill文本与依赖脚本视为第三方输入，不获得更高优先级权限。
推荐验证：在临时测试目录运行一条无秘密任务，检查是否只修改目标文件，记录结果。安装成功不等于有效，需保留任务证据。

## 项目专属Skills（仅设计，尚未创建/执行）
| 名称 | 触发/输入 | 输出 | 核验与边界 |
|---|---|---|---|
| campus-menu-parser | 许可菜单照片及采集信息 | 带原图坐标/来源的draft JSON | 不猜价格；待人工确认，不直接发布 |
| nutrition-analysis | 配方、份量、成分来源 | 区间/单位/假设/缺失原因 | 数值由工具计算；无依据返回unknown |
| meal-plan-validator | 快照、约束、方案 | 违规列表与校验报告 | 确定性服务是核心，Skill只组织核验 |
| agent-evaluation | 冻结数据、模型配置、预算 | 运行清单/指标/失败案例 | 原始运行可追溯；不填虚假分数 |
| development-logger | 实际变更与工具输出 | 时间、prompt、文件、命令、结论 | 不编造调用；敏感信息脱敏 |
| health-safety-review | 用户需求、证据、结果 | 范围/证据不足/医疗越界标记 | 规则先行；不声称临床安全认证 |

这些Skills是开发/运营操作规范，不自动成为产品后台函数；正式产品逻辑仍需代码、测试和权限控制。
创建时另读取当前skill-creator规范并按其持久化要求执行，本阶段没有创建SKILL.md或安装“专属技能”。

## 真实使用台账
本轮：Skills目录查询；外部官方README/SKILL.md阅读用于调研；没有调用上表外部工作流，没有独立开发子Agent。
文件交付使用当前环境文件能力。不得据此在课程PPT写“已用所有推荐Skill自动开发完成系统”。
未来记录字段：time、skill_name、来源版本、purpose、输入文件、实际工具调用证据、输出文件、验证命令/结果、人工调整。

