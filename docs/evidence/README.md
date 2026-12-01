# 提交一条可核验的开发记录
成员把事件按行追加到 docs/evidence/本人编号/TASK-编号.jsonl，并在原任务日志解释关键取舍。每个事件关联具体产物或 GitHub 提交。示例请读 [组员补充指令](../../prompts/AI-DEVELOPMENT-RECORD.md)，字段以 [schema.json](schema.json) 为准。PLUS 订阅只描述平台，模型版本以界面或服务返回值为准。

在仓库根目录执行：
```sh
python scripts/validate_evidence.py
python scripts/summarize_evidence.py
python scripts/summarize_evidence.py --help
```
A 在汇报前从最新完整克隆运行两条命令，审核 reports/generated/ 并随 PR 更新。只向自己目录和独立任务日志写证据。测试夹具仅存 tests/，产品运行中真实发生的测试仍可登记 test 事件；演示与替身按实际模式标记。使用稳定 event_id，API 调用另记唯一 run_id。成本必须带币种。同一调用的使用与验证在原事件上更新。提交前人工检查隐私、公开许可及引用内容，自动校验只检查明显模式。
无本地 Git 历史时采用 git-snapshot.json 内注明修订的 GitHub 提交快照；归属以成员事件和任务证据为依据。