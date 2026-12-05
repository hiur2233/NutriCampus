# 冻结版系统说明

业务验证基线 [8cfc397](https://github.com/hiur2233/NutriCampus/commit/8cfc3975d6e5263a3d37b3de1bc4e1f5e3ecfd10)。浏览器、API 与 SQLite 在同一机器上运行。联网模型由后端按配置选择。

```mermaid
flowchart LR
    UI["Edge / Chrome · HTML、CSS、JavaScript"] --> API["Python 同源 HTTP · API v1"]
    API --> DB["SQLite · 校园及快照库"]
    API --> SAT["OR-Tools CP-SAT / 枚举"]
    API --> AG["Agent · BM25 · 图片草稿"]
    AG --> DS["DeepSeek · 可选文本与视觉"]
```

```mermaid
sequenceDiagram
    participant W as 工作台
    participant A as HTTP 约束入口
    participant S as Supervisor
    participant P as 本地 Planning
    participant R as Review
    W->>A: 文本与已确认条件
    A->>S: 条件与最多 24 条相关菜品摘要
    S->>P: 结构化意图或澄清
    P->>P: 从完整 SQLite 目录筛选并求解
    P->>R: 经独立校验的餐盘与解释所需类别
    R->>A: 正常解释或规则说明
    A->>W: 校验后餐盘、声明条件及实际事件
```

Supervisor 只理解或澄清条件。Planning 调用本地求解工具，保留和排除项作为硬约束，历史重复偏好作为参考。Review 的独立约束校验通过后才请求解释。解释失败时用规则说明呈现原合规餐盘，状态为 `degraded`。无合规候选时返回空盘。价格来自菜单权威字段。BM25 匹配获准片段，正式语料缺证据时保留空引用。视觉入口生成草稿，核验之前不进入菜库。

## SQLite 实体

```mermaid
erDiagram
    DISHES {
        TEXT id PK
        TEXT name
        TEXT canteen
        TEXT window
        TEXT category
        INTEGER price_fen
        INTEGER available
        TEXT origin
        TEXT source
    }
    CAMPUS_DISHES {
        TEXT id PK
        TEXT name
        TEXT canteen
        TEXT window
        TEXT category
        INTEGER price_fen
        TEXT source
        TEXT review_state
        TEXT price_unit
        TEXT details
    }
    CAMPUS_CANDIDATES {
        INTEGER line_number PK
        TEXT offering_id
        TEXT reason
        TEXT original
    }
```

`dishes` 为旧快照表，另有可空的辣、肉、蛋、菌菇标记。校园库中两张表是同一批数据的纳入及排除输出，之间没有物理外键。来源登记 CSV 以编号关联，辣度 CSV 以供餐编号并核对菜名及食堂。参考辣度位于 `spice_evidence`。正式知识库为 JSONL，答辩记录与会话选择由浏览器本地管理；当前系统没有账户数据库或生产级实时库存。

## 技术栈与功能

| 层 | 已使用 | 主要入口 |
|---|---|---|
| 页面 | 原生 HTML / CSS / JavaScript，响应式 UI | [apps/web](../../apps/web/) 的工作台、菜单、换菜、知识、记录与决策实验室 |
| 后端 | Python 3.11+ 标准库 HTTP、SQLite，Windows PowerShell | [server.py](../../services/api/server.py) · [campus_menu.py](../../services/api/campus_menu.py) |
| 求解 | OR-Tools 9.15.6755、CP-SAT、备用枚举 | [优化器](../../services/api/optimization/) 的同食堂、预算、分类、标签及排除复核 |
| AI | DeepSeek Flash、结构化 JSON、三阶段工作流、BM25 | [agents](../../agents/) |
| 数据 | 校园 CSV、公开引用、营养参考模板，演示数据独立 | [校园数据](../../services/api/campus_data/) · [知识库](../../knowledge/) |
| 验收 | unittest、GitHub Actions、Edge CDP、Playwright | [测试](../../tests/) · [冻结版 CI](https://github.com/hiur2233/NutriCampus/actions/runs/47480885671) |

| HTTP 路由 | 用途 |
|---|---|
| `GET /api/status` | 检查模式、API 版本及模型配置 |
| `GET /api/menu` | 菜单、食堂、价格单位、来源与证据等级 |
| `POST /api/plan` | 确定性配餐及合规校验 |
| `POST /api/chat` | 自然语言配餐与换菜，确认条件或返回澄清 |
| `POST /api/knowledge` | BM25 知识问答、来源、适用范围与拒答 |
| `POST /api/menu-preview` | JPEG / PNG 菜单草稿，不自动入库 |

完整字段、错误状态和多轮请求见 [接口合同](../../contracts/API.md)。
