# PROMPTS_SUMMARY

- TASK-003-E-20261201-001 · prompt · E-DATA development instruction （1，used/manual） 读取E组任务边界、正式菜单表头、数据来源和人工核验要求。 → 确认只修改datasets、knowledge、experiments/cases、本人日志和E组证据。。 限制：附件未保存到公开仓库。。证据：docs/logs/TASK-003.md、datasets/README.md
- TASK-012-E-20261201-001 · prompt · AI development evidence instruction （1，used/manual） 读取统一记录要求并约束只记录实际发生的工具、来源、测试和人工核验。 → 确认使用本人E组JSONL、任务日志和仓库相对证据路径。。 限制：附件未保存到公开仓库。。证据：docs/logs/TASK-012.md、docs/evidence/E/TASK-012.jsonl
- TASK-008-A-integration-prompt · prompt · A组下一阶段开发指令 （未知，used/local） 沿用现有 v1 接口和 A 组权限进行集成。 → 模块适配、导入预检、回归及 CI。。 限制：未知。证据：docs/logs/TASK-008.md
- TASK-008-A-offline-prompt · prompt · A 组正式开发指令与统一证据指令 （未知，used/local） 以 main 的任务板、合同和 Schema 核对剩余任务。 → 保留已验证功能，推进独立的环境验收和回退修复。。 限制：未知。证据：docs/logs/TASK-008.md
- TASK-006-A-instructions · prompt · TASK-006 人工智能实验准备 （未知，used/local） 延用 A/E 分工和正式证据格式。 → 对未接入变体保留缺测状态，题集与答案由 E 冻结。。 限制：未知。证据：docs/logs/TASK-006.md、reports/experiments/README.md
- TASK-011-D-20261201-004 · prompt · TASK-011 implementation brief （main@7e684c9，used/manual） 以真实 HTTP 优先、Mock 显式标注、展示未知/无解/失败/降级和来源、完成桌面与手机验收为约束。 → 形成三视图工作台和规则降级换菜流程。。 限制：未保存完整用户提示词，仅记录任务约束。。证据：taskpacks/D-FRONTEND.md、contracts/API.md
- TASK-010-C-20261202-009 · prompt · TASK-010 implementation prompt v1 （v1，used/manual） 执行用户专属C组指令；对子Agent限定所有权、复用A、独立校验、真实实验和不伪造调用要求。 → 三个限定子任务完成，主线程完成求解器与交付。。 限制：完成后补记；timestamp为记录时间，具体实验运行时间以manifest为准。。证据：docs/logs/TASK-010.md
- TASK-010-C-20261202-010 · prompt · Experiment validation follow-up v2 （v2，used/manual） 要求将实验时限和求解器对齐并在创建输出前拒绝错参，保留原实验runner对应源码。 → 增加参数、防覆盖、错误统计和真实小样回归验证。。 限制：完成后补记；timestamp为记录时间，具体实验运行时间以manifest为准。。证据：docs/logs/TASK-010.md、tests/optimization/test_experiments.py
- TASK-008-A-E-intake-20261202-prompt · prompt · E组离线交付审核与系统集成 （未知，used/manual） 遵照组长本轮任务指令和仓库贡献范围，优先执行真实性及公开范围检查 → 范围、授权边界、测试和角色交接写入审计记录。 限制：未知。证据：docs/logs/TASK-003-E-INTAKE-20261202.md
