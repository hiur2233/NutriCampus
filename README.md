# 膳知 · NutriCampus

浙江工业大学校园膳食课程项目。按预算、食堂、口味和已确认的忌口筛选 1,197 道校园参考菜。支持配餐、对话换菜、营养区间和带来源的知识问答。

**业务版本已冻结。** 默认运行规则模式，可离线演示。菜单价格、供应与实际辣度以食堂为准。

## Windows 启动

从仓库根目录运行。需 Python 3.11 或更新版本。

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-campus.ps1
```

打开 [本地工作台](http://127.0.0.1:8000/)。首次安装 OR-Tools 时需要网络，已有依赖时可加 `-SkipInstall`。其他操作系统、可选模型配置与答辩流程见 [安装复现与操作手册](reports/delivery/OPERATIONS.md)。

| 查阅内容 | 入口 |
|---|---|
| 交付清单、截图、剩余缺口 | [最终交付索引](reports/delivery/INDEX.md) |
| 架构、实体、技术栈及接口 | [系统说明](reports/delivery/SYSTEM.md) |
| 对照数据及图表 | [实验归档](reports/delivery/EXPERIMENTS.md) |
| 成员贡献和 AI 工具 | [开发证据](reports/delivery/CONTRIBUTIONS.md) |
| 当前状态与决策 | [项目状态](PROJECT_STATUS.md) · [任务表](TASKS.md) · [决策日志](DECISION_LOG.md) |
| 实际代码及历史版本 | [前端](apps/web/) · [后端](services/api/) · [Agent](agents/) · [Phase 0](docs/archive/phase0/README.md) · [V3 原型](prototype/) |

课程报告与答辩 PPT 留待下一阶段。
