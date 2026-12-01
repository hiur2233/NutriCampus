# 前端工作区

TASK-011 提供无需构建步骤的原生 HTML/CSS/ES Modules 工作台，直接使用同源 `/api` 接口。页面包含响应式配餐、规则换菜、营养区间、来源、无解/失败/降级状态、真实事件时间线和本机餐盘记录。

从仓库根目录启动：

```powershell
python -m services.api.server --port 8000 --web-dir apps/web
```

浏览器打开 `http://127.0.0.1:8000/`。文本模型未配置时，对话接口返回规则提示，前端会明确标注并回退到 `/api/plan` 进行换菜预览；不会伪造模型节点或事件。

测试见 [tests/frontend](../../tests/frontend/README.md)。设计依据见 [UI_DESIGN.md](../../docs/archive/phase0/docs/UI_DESIGN.md)。
