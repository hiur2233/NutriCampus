# PR #13 后续检查：数据访问已解决，属于校园参考模式

检查基线 main@fd397717ad1c0826edb65e5eafa8ab7d03ff5092；C源实现基线 a9e858d。本报告追加于上一版合成实验之后，保留旧观测与当时的blocked输入状态。

## 已实核对的输入

公开逐行文件已在 `services/api/campus_data/zjut-20261202.csv`，来源登记为同目录 `zjut-20261202-sources.csv`。实际调用A导入器，1479原始行导入1197，282留作候选；其中养贤府767、家和堂430。候选原因：分类待确认160、无有效固定金额5、计价依据不足116、加量项1。

原始公开CSV SHA256：`df9892e235b552aa9d94ec13633d9e91ecd9319da83ec93e6867126a2b1e41bc`。
规范化1197内部快照SHA256：`ba1d7fb99deb1f294eae4d24ed3777210f61d623be1ff3d5a3488e08a2eed480`，与A发布记录完全相同。export_snapshot.py再次生成的输入JSON字节与本轮实测文件完全一致。

**数据类型为供应未知的校园参考菜单（campus_reference），不是已核验单餐。** 1197项全部needs_review/supply_status=unknown，spicy/meat/egg/mushroom均未知。内部available=True是A的参考资格映射，不代表实际已确认可售；公开接口由A还原unknown。人工核验仍0，不能宣传为营养或过敏原测量。

旧的datasets/README.md仍有“公开仓库只有说明”等未同步描述。本次以新合并PR #13的实际CSV、A新入库日志及实际导入结果为准，不修改E文档。

## 实际联调发现并修复

A新CSV的单位分布：份1162、套27、个5、根1、只2；price_basis为serving757、package440。其中大量完整套餐以份为标签。旧C只接受份/套并把package强制绑定套，会误拒绝合法固定订单。

C现按A明示固定数量单位校验（包括个/碗/根/只等及正整数数量前缀），price_basis仍限serving/package，package仍要求套餐类别。完整餐盘依据category，单位标签不更改类别；不除以件数、不变换整数分价格，斤/克/kg等称重单位及未知单位继续拒绝。回归包含6个1200分仍为一个1200分主食订单，不换算单件价格。

## 真实参考快照配对结果

保持两后端相同筛选、目标及2秒活动预算，8种条件、每种3次；完整1197条输入均传入C，未使用500条截断。

| 后端 | 实际观测 | 完成 | 已证无解 | 均值ms | P50ms | P95ms | 最大ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| cp_sat | 24 | 24 | 6 | 65.577 | 51.294 | 85.461 | 386.768 |
| enumeration | 24 | 24 | 6 | 44.827 | 41.916 | 58.845 | 82.495 |

48/48完成，24对均完成，18对双方有解且首选已证最优，目标18/18一致；108个返回盘0硬约束违规、0预算违规、0超时。低预算和明确noEgg条件均无解，未把配料未知改成不含。营养全部unknown。

本轮真实参考数据上枚举P50比CP-SAT小；首次CP导入也保留在完整调用耗时中。该结果混合8类请求且样本较小，不能扩大为全部真实校园场景或真实供应核验表现。不能用之前1479合成曲线替代此1197参考数据结果。

## 尚未闭环的部分

A已合并的C_OPTIMIZER_MAX_DISHES仍为500；当前main的C仍是第一阶段500上限，C第二阶段尚待用户网页提交。因此全校1197条经产品HTTP未必启用C，仍可能走A枚举。C直接算法1197实测通过，不冒称整站已取消500门禁。

同步PR #13后，原有两项1479 HTTP/适配器强制C断言暴露A门禁，初次回归为1failure+1error，原始输出保留。两项明确标为等待A更新的skip，不把它们改成通过；另有A门禁与测试覆盖后C启用的独立用例持续执行。

最终C回归89项：87通过、0失败、2因A门禁skip。新增3项直接验证公开1197输入/单位/两食堂CP与noEgg无解。A自身后端回归结果见同目录backend-regression.txt。本轮Linux，第二阶段Windows未实测。

## 复现

```sh
python services/api/optimization/results/real-reference-1197-20261202/export_snapshot.py --out test-results/campus-1197-audit.json
python -m services.api.optimization.scale_experiments --out test-results/real-reference-new-run --sizes --snapshot test-results/campus-1197-audit.json --snapshot-kind campus_reference --repeat 3
```

输出必须用新目录；快照文件存在时拒绝覆盖。模块运行不调用DeepSeek，不消耗模型预算。原48条observations、manifest、runner-source.py与summary保存本轮实际结果。
