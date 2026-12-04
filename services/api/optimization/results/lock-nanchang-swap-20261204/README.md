# TASK-010 · 保留南昌拌粉、排除煎蛋（2026-12-04）

基于已交付算法 `17b361a`，直接传入 C 内部关键词，不依赖 A 的 AI 传参或 D 的近期推荐历史。算法 solver.py / budget_policy.py / validation.py 与该版本完全一致。

A 公共 CSV 1479条经导入得到1197条校园参考记录；全部待核验、实际供应未知。菜单中家和堂有两条同名拌粉，逐条锁定**编号**，不按同名替换：

| 必须保留的供餐编号 | 名称及原价 | CP-SAT返回总价 | 枚举返回总价 |
|---|---|---|---|
| FOOD-20261202-0012 | 南昌拌粉 ¥7 | ¥30 / ¥30 / ¥10 | ¥30 / ¥30 / ¥10 |
| FOOD-20261202-0367 | 南昌拌粉 ¥10 | ¥30 / ¥30 / ¥13 | ¥30 / ¥30 / ¥13 |

排除家和堂“煎蛋” `FOOD-20261202-0001`。原餐盘明确包含拌粉、煎蛋和一份蔬菜，先由 A 校验为可行，再进行换菜。条件固定家和堂、预算3000分、口味all、prefs为空。

调用示例（锁定7元记录）：

```python
payload = {
    "canteen": "家和堂", "budget_fen": 3000,
    "prefs": [], "taste": "all",
    "excluded_ids": ["FOOD-20261202-0001"]
}
result = solve(payload, dishes, recommendation_context={
    "required_ids": ["FOOD-20261202-0012"]
})
```

4次调用、12套返回全部通过：指定ID保留、煎蛋ID排除、存在其它配菜、权威价格一致且不超30元；每盘通过C独立校验（含required_ids）及A的原硬约束校验。6项真实参考专项测试通过。没有修改算法或食材标签；本次按煎蛋供餐编号排除，省钱盘中的“卤蛋”仍可出现。若另有不吃蛋的要求，须单独明确，其严格配料标签仍未知。

`direct/manifest.json` 保存数据/代码哈希、两条拌粉与煎蛋来源记录及环境；`observations.jsonl` 保存全部餐盘、名字、价格、参数、求解状态与两套校验结果；`summary.json` 标注AI传递未测、无需D、算法未改。当前测试是参考菜单形式可行性，不保证当天供应或已人工核验单餐。实际使用的后端由每条diagnostics.backend记录。

后续只需A接通AI换菜参数，即可用网页口述“保留南昌拌粉，把煎蛋换成另一道配菜”联调。针对当前已选拌粉的**准确供餐ID**检查C入参：缺失/传错由A/B查传递，正确传入required_ids而未保留由C查算法。既要转发保留ID，也要转发煎蛋excluded_ids和原预算/食堂/忌口/口味，并在返回处重新复核。D近期历史是另一条并行任务，不作为本轮换菜联调前置。

没有调用付费模型、运行浏览器或验证AI链路。复现（仓库根目录，依赖装在同一Python环境）：

```powershell
python services/api/optimization/results/lock-nanchang-swap-20261204/run_verification.py --out test-results/lock-nanchang-new
python -m unittest discover -s tests/optimization -p test_authorized_campus_snapshot.py -v
python scripts/validate_evidence.py
```
