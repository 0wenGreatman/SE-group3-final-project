# JoinPal Playwright 瀏覽器回歸報告

**執行結果 `PASS`。**

- `run_id` `local-20261212-135844-9013a8`
- 時間 `2026-12-12 13:58:44 +0800` 至 `2026-12-12 14:00:34 +0800`（Asia/Taipei）
- Git 基線 `b023d4af66afa147587c2d4071ce590cd1ffbf17`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Playwright 模擬 API 回歸 | `PASS` | 83 passed (1.8m) | 109.75 秒 | [執行紀錄](../test-runs/local-20261212-135844-9013a8/01.log) |

## 執行指令

- Playwright 模擬 API 回歸，工作目錄 `code\frontend`，指令 `npm.cmd run test:browser`
