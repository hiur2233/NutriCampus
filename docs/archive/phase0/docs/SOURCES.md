# 来源与核验记录
检索日期：2026-11-30（北京时间）。以下均优先官方文档/项目仓库；开源项目的license与模型权重license需安装前单独核验。网页可访问不证明服务账户/模型可调用。这里只记录事实与短摘要，不打包网页全文。

| ID | 官方来源 | 本轮证据/用途 |
|---|---|---|
| S01 | https://www.eatthismuch.com/ | 打开成功；预算/偏好/日程配餐介绍 |
| S02 | https://cronometer.com/ | 打开成功；饮食记录与营养信息呈现 |
| S03 | https://www.strong.app/ | 打开成功；训练记录与回顾设计参考 |
| S04 | https://docs.langchain.com/oss/python/langgraph/overview | 打开成功；状态/节点/边、持久执行、人机交互 |
| S05 | https://developers.google.com/optimization/cp/cp_solver | 打开成功；整数约束、CP-SAT求解状态 |
| S06 | https://vite.dev/guide/ | 打开成功；前端开发/构建用途 |
| S07 | https://fastapi.tiangolo.com/ | 打开成功；类型化Python API方案候选 |
| S08 | https://docs.trychroma.com/docs/overview/introduction | 打开成功；向量/元数据检索 |
| S09 | https://playwright.dev/docs/intro | 打开成功；浏览器测试与安装 |
| S10 | https://docs.pytest.org/en/stable/ | 打开成功；Python测试 |
| S11 | https://api-docs.deepseek.com/quick_start/pricing/ | 打开官方价目；模型ID、能力、高峰/非高峰价格；未实调 |
| S12 | https://www.alibabacloud.com/help/en/model-studio/model-pricing | 打开官方价目，页面更新日2026-11-30；核对VL地域/阶梯价格 |
| S13 | https://www.cnsoc.org/bookpublica/0522202019.html | 官方搜索结果有指南内容；直接打开一次超时，不声称全文获取 |
| S14 | https://nynct.fujian.gov.cn/ztzl/lwlb/lsqk/202206/t20220613_5928836.htm | 政府站搜索结果列八准则、来源国家卫生健康委；公开教育来源候选 |
| S15 | https://www.who.int/news-room/fact-sheets/detail/healthy-diet | 打开成功；一般饮食教育来源，未入库 |
| S16 | https://fdc.nal.usda.gov/api-guide/ | 打开成功；公开成分API、CC0及密钥责任 |
| S17 | https://github.com/obra/superpowers/blob/main/README.md | 打开成功；Skills与宿主安装说明 |
| S18 | https://github.com/anthropics/skills | 打开成功；技能来源仓库 |
| S19 | https://raw.githubusercontent.com/anthropics/skills/main/skills/frontend-design/SKILL.md | 原文读取；仅调研 |
| S20 | https://raw.githubusercontent.com/anthropics/skills/main/skills/webapp-testing/SKILL.md | 原文读取；仅调研 |
| S21 | https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md | 打开成功；外部技能创建方案 |
| S22 | https://raw.githubusercontent.com/obra/superpowers/main/skills/systematic-debugging/SKILL.md | 原文读取；GitHub目录访问受限后改原文 |
| S23 | https://raw.githubusercontent.com/obra/superpowers/main/skills/verification-before-completion/SKILL.md | 原文读取；未安装 |
| S24 | https://nodejs.org/en/about/previous-releases | 打开成功；采用受支持LTS的依据 |
| S25 | https://github.com/PaddlePaddle/PaddleOCR | 打开官方仓库；OCR备选，未安装 |
| S26 | https://github.com/FlagOpen/FlagEmbedding | 打开官方仓库；中文embedding备选，未下载权重 |
| S27 | https://github.com/vibrantlabsai/ragas | 原explodinggradients地址跳转至此；评价工具备选 |
| S28 | https://modelcontextprotocol.io/docs/getting-started/intro | 官方说明MCP外部工具连接协议，首期不选 |
| S29 | https://ui.shadcn.com/docs | 官方组件目录，设计/实现参考 |
| S30 | https://echarts.apache.org/en/index.html | 官方图表库介绍，按需选用 |

检索式示例：LangGraph overview durable execution structured output OR Tools CP SAT official；DeepSeek API pricing model prices official；Qwen API pricing vision Alibaba Cloud official；obra superpowers skills anthropics skills frontend-design webapp-testing GitHub；site.nhc.gov.cn 中国居民膳食指南 2022 八准则；site.fdc.nal.usda.gov API guide FoodData Central。
先搜索发现，再打开官方页；未用第三方价格博客作为定价依据。模型价目属于动态信息，正式采购/运行前再核对，日志记录价目版本。
失败记录：MyFitnessPal官网403；中国营养学会该页直接访问超时；若干GitHub skills目录受限，但相关raw原文可读取。不得将失败页面说成已完整体验。
对未详细阅读的开源项目，仅确认来源与定位，不宣称许可证/版本兼容性/性能均已验证。

