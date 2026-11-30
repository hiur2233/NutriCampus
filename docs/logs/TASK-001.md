# TASK-001 工程初始化记录

日期 2026-11-30。开发工具 Codex Work，当前模型 GPT-6.2-astra。任务来源为组长的《NutriCampus Phase 0.5 —— GitHub 统一工程初始化》。关键要求为“GitHub 将作为整个项目唯一的正式工程中心”“请优先复用现有资料”“不要直接覆盖 main”。组长提供仓库与方向，合并及后续阶段授权待审核。

实际过程：本地 git ls-remote 遇到 DNS 解析错误，改用 GitHub 连接读取 hiur2233/NutriCampus。基线 e24bd0506188d76deb331f4436827478a2b6182f，仅有 README.md。保留原简介，创建 init/TASK-001-ai-ready 供评审。
实现逻辑：复用 Phase 0 ZIP 的原始文件树、在根目录维护现行规则和阶段摘要，任务与运行记录分开。整理五份可复制提示词及各工程目录的职责说明。正式产品代码未开发。
原型原件及前次审查副本 SHA-256 相同，为 13cd973754c63cd2c855c4f51e95c61102430af608132fe3e2763bc0293a79c6。归档源为本地 Phase 0 ZIP。结构、Markdown 链接、档案及原型的检查结果见同目录 TASK-001-validation.json。
工具：GitHub 连接、PowerShell、本地 Python 与文件编辑。文件管理能力用于查阅交付规则；外部推荐 Skills 与项目专属 Skills 均未安装或执行。独立开发子 Agent 与产品 Agent 均未调用。当前记录不含产品模型 API 实调或业务测试。
修改范围：根目录工程规范、prompts/、skills/、docs/、prototype/、apps/web/、services/api/、agents/、datasets/、experiments/、tests/。本任务的实际提交和 PR 由 GitHub 历史关联。
