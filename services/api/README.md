# 本地 HTTP 服务

从仓库根目录运行 `python -m services.api.server --port 8000`。
浏览器可访问 http://127.0.0.1:8000/api/status 和 http://127.0.0.1:8000/api/menu。

PowerShell 配餐示例：

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/plan -Method Post -ContentType application/json -Body '{"budget_fen":2000,"goal":"strength","taste":"mild","prefs":["noEgg"]}'
```

协议见 [公共 API](../../contracts/API.md)。服务绑定本机，前端开发服务器用同源代理转发 /api 到本端口。NUTRICAMPUS_DB 可指定 SQLite 路径。状态接口检查配置齐全性。

聊天当前返回 needs_clarification，菜单图片预览返回503，等待B组模块集成。内置菜单与营养模板标为演示数据。回归命令为 `python -m unittest discover -s tests/backend -v`。