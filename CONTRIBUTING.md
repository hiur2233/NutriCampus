# 小组协作与提交

1. 获取最新 main，查看 TASKS 的状态和依赖。领取时在 GitHub 网页编辑任务行，用新分支和简短 PR 登记状态、执行人、日期、拟用分支。组长检查占用后合并。已有同编号执行分支请联系原执行者。
2. 从最新 main 建 task/TASK-编号-英文短名 分支。提交格式为「类型(TASK-编号): 做了什么」，类型可选 docs、feat、fix、test、data。初始化分支为 init/TASK-001-ai-ready。
3. 限定本任务文件范围，完成后检查 git diff 和 git status，将实际工具、协助角色、人工核验与测试写入 docs/logs/TASK-编号.md。文档检查链接和内容一致，数据检查来源和单位，代码执行能覆盖变更的测试。
4. 将任务置待审核，提交 PR 到 main，说明目标、改动、验证与未测项、依赖及影响。附脱敏证据和任务日志。至少一位组长或其他组员核对后合并。规则属于团队约定，仓库保护设置由维护者管理。
5. 审核通过后同步 TASKS 为已完成并附 PR。阶段变化更新 PROJECT_STATUS；技术决定更新 DECISION_LOG；影响摘要时同步 AI_CONTEXT。每项状态只在对应正式文件维护。
6. 同改文件先拉取最新 main，在任务分支处理冲突。逐段保留双方有效变更，遇到业务冲突请相关成员和组长裁定，重新验证后推送。避免强推覆盖他人历史。

本地典型操作（使用实际编号与分支）：
```bash
git switch main
git pull --ff-only
git switch -c task/TASK-003-menu-sample
git status
# 只暂存本任务允许公开的文件，然后提交并推送
git push -u origin HEAD
```
网页提交见 [组员指南](docs/MEMBER_GUIDE.md)。敏感数据核验可记录证据编号与审核结论，原始个人资料保留在许可位置。
