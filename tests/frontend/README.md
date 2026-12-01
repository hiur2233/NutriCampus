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

浏览器脚本覆盖桌面与 390px 手机视口、真实首页摘要、配餐、自然语言规则回退换菜、事件时间线、菜单 HTTP 识别 503、Mock 未知营养、Mock 识别草稿、决策实验室、本机记录、横向溢出和断网状态。截图写入 `tests/frontend/evidence/`。截图与结论只来自实际运行，不替代人工视觉审核。
