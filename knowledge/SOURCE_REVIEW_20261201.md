# 公开知识来源核验记录

核验日期：2026-12-01（Asia/Shanghai）

执行方式：Codex 原生终端调用 `curl.exe -L --ssl-no-revoke`，直接访问公开页面，
读取 HTTP 状态、页面标题、页面内 `datePublished/dateModified` 和摘要相关段落。
未保存第三方全文，临时 HTML 只用于核验，不入库。

| 来源 | 结果 | 日期 | 页面 SHA256 | 限制 |
|---|---|---|---|---|
| 中国营养学会膳食指南 2022 | HTTP 200，标题和八准则内容可核对 | 2022 | `498AD027FE42FA0B82CF36F9004F1AC3B6548FFFC52F136FD59B645119FFB0FA` | 官方 HTTPS 出现 `SEC_E_WRONG_PRINCIPAL`；本次通过 HTTP 入口核对，人工复核仍待完成 |
| WHO Healthy diet | HTTP 200 | 2026-01-26 | `3B8C30A06DB1CC817845E1AB17D6D53C7C55BDA0CE37F62B3A23143D5396B23F` | 页面英文；中文摘要需人工确认忠实性 |
| WHO Physical activity | 重试后 HTTP 200 | 2026-11-04 | `0C87657E2ED769D89E485CB75B9195035F405D1234E3809257AE47F1CA4D25AC` | 页面英文；只用于一般活动教育 |
| WHO Food safety | HTTP 200 | 2026-06-04 | `205206909775E91AA8A6FAEDD8768049021A64611B814754441C0D04AC8D2448` | 页面英文；不提供食堂实时安全结论 |
| WHO Five keys | HTTP 200 | 未公开 | `FBA8FB9085AA2CB71706131BEB9BAAC2CC7DE136575BE28C0555EDC7F52B93C7` | 未发现发布日期 |
| FAO/WHO Codex | 重定向到 `https://codex.fao.org/`，HTTP 200 | 未公开 | `9A9CCE6CE3EF249185048058FD063911D9392155C7B063B0D828A38B3C1F9284` | 只核对入口，未核验具体标准条款 |
| USDA FoodData Central | 连接重置，未取得页面 | 未知 | 空 | 不得声称已使用 FDC 数值 |

## 实际命令

```powershell
curl.exe -sS -L --ssl-no-revoke --connect-timeout 15 --max-time 60 `
  -o .tmp/sources/who-healthy-diet.html `
  https://www.who.int/news-room/fact-sheets/detail/healthy-diet

curl.exe -sS -L --ssl-no-revoke --connect-timeout 15 --max-time 60 `
  -o .tmp/sources/who-food-safety.html `
  https://www.who.int/news-room/fact-sheets/detail/food-safety

curl.exe -sS -L --ssl-no-revoke --connect-timeout 15 --max-time 60 `
  -o .tmp/sources/who-physical-activity.html `
  https://www.who.int/news-room/fact-sheets/detail/physical-activity

curl.exe -sS -L --ssl-no-revoke --connect-timeout 15 --max-time 60 `
  -o .tmp/sources/who-five-keys.html `
  https://www.who.int/activities/promoting-safe-food-handling/five-key-to-safer-food
```

## 人工复核要求

1. 复核中文摘要是否忠实于英文原文。
2. 优先重新打开中国营养学会官方 HTTPS 页面；证书恢复后再确认。
3. 对任何进入产品回答的片段标注 `source_id` 和适用范围。
4. 需要具体营养数值时另找有份量、配方和许可的成分数据，不从本页推算。
