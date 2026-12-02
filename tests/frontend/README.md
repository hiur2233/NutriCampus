# TASK-011 前端测试

基础测试只使用 Python 标准库，并启动真实本机 `services.api.server`：

```powershell
python -m unittest tests.frontend.test_frontend_contract -v
```

浏览器验收通过 Chrome DevTools Protocol 驱动本机 Microsoft Edge，不下载额外浏览器，可自动启动隔离的 API：

```powershell
python -m pip install websocket-client
python tests/frontend/e2e_cdp.py
```

浏览器脚本覆盖桌面与 390px 手机视口、真实首页摘要、自然语言条件提炼与配餐、连续换菜、请求失败重试、事件时间线、菜名/价格/食堂/楼层/类别筛选、1200 条菜单分批渲染、菜单 HTTP 识别 503、Mock 未知营养、Mock 识别草稿、决策实验室、真实模型成功返回的显式测试替身、可访问名称、减少动效、横向溢出和断网状态。测试替身不会记为真实模型调用。第二阶段截图使用 `phase2-` 前缀，原第一阶段截图保留作为优化前证据。截图与结论只来自实际运行，不替代人工视觉审核。

正式结构化证据位于 `docs/evidence/D/TASK-011.jsonl`；截图仍保留在 `tests/frontend/evidence/`，由正式记录按原路径引用。
