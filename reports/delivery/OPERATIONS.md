# 操作手册与安装复现

答辩建议先使用校园规则模式。Windows 与 Ubuntu 的项目 CI 均有通过记录。

## 安装与启动

Windows 在仓库根目录运行。Python 3.11+，可使用 Anaconda 的解释器。

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-campus.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\start-campus.ps1 -SkipInstall -Smoke
```

第一条打开浏览器。第二条只核查 SQLite、1,197 道菜和规则配餐。已经安装 OR-Tools 的答辩机也可在第一条加 `-SkipInstall`。控制台提示的地址默认为 `http://127.0.0.1:8000/`。用 Ctrl+C 停止。端口被占用时传入 `-Port 8010`。

Ubuntu 或手动安装时，从仓库根目录执行。

```bash
python -m pip install -r services/api/optimization/requirements.txt
python -m services.api.campus_menu --menu services/api/campus_data/zjut-20261202.csv --sources services/api/campus_data/zjut-20261202-sources.csv
NUTRICAMPUS_AGENT_MODULE=agents NUTRICAMPUS_OPTIMIZER_MODULE=services.api.optimization NUTRICAMPUS_ENABLE_LIVE=0 python -m services.api.server --port 8000 --web-dir apps/web --menu-mode campus
```

要展示 27 道演示菜，启动参数改为 `--menu-mode demo`。缺依赖时可用规则枚举。正式对比图中的 CP-SAT 成绩仅适用于已装 OR-Tools 的实验环境。

## 按页面演示

1. 打开菜单，切换养贤府或家和堂，点开菜品来源，核对供餐编号、价格单位和标签依据。实际供应显示未知。
2. 打开配餐工作台，选择家和堂、20 元、不吃辣，再生成。不辣允许参考标签，页面会标明参考等级。
3. 若有合适的三件套餐盘，选中候选。使用锁定或输入「保留主食，保留蔬菜，换一道配菜」。在预览中核对被排除编号、新旧价格和说明，再应用。连续换菜沿用已确认条件。
4. 点开决策实验室，查看实际求解、来源与约束事件。Review 解释失败时，通过校验的盘仍可应用，页面显示规则说明。若没有数据或条件冲突，按提醒回到表单确认。
5. 输入知识问题，例如「健康饮食有哪些核心原则？」。断网时使用 BM25 本地摘录，可检查来源和适用范围。资料不足时查看拒答。
6. 菜单图片只在配置有视觉能力时返回草稿。答辩可展示历史截图与空白降级。历史验收截图见 [素材索引](INDEX.md)。

联机功能保留可配置。仅在另行获准的产品演示中才在本人电脑设置 `.env` 并使用 `-Live`；本次取消的正式付费实验入口已禁用。保持默认规则模式可避免新模型费用。

## 验证与归档

```bash
python -m unittest discover -s tests/backend -v
python -m unittest discover -s tests/optimization -v
python -m unittest discover -s tests/agents -v
python -m unittest discover -s tests/frontend -p test_frontend_contract.py -v
python scripts/validate_evidence.py
python scripts/summarize_evidence.py --out reports/generated
```

冻结版上的供餐价格、实际辣度与供应以食堂为准，营养区间供一般膳食教育参考。严格配料条件下缺证据的行会被排除。现场验收缺口见 [项目状态](../../PROJECT_STATUS.md)。
