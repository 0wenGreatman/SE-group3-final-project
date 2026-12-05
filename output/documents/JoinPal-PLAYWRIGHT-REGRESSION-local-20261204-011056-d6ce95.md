# JoinPal Playwright 瀏覽器回歸報告

**執行結果 `PASS`。**

- `run_id` `local-20261204-011056-d6ce95`
- 時間 `2026-12-04 01:10:56 +0800` 至 `2026-12-04 01:11:51 +0800`（Asia/Taipei）
- Git 基線 `9792ab9389994fcd9964eaf4a02fcf511e0d8ca2`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Playwright 模擬 API 回歸 | `PASS` | 68 passed (53.3s) | 54.69 秒 | [執行紀錄](../test-runs/local-20261204-011056-d6ce95/01.log) |

本次使用 `tests/run_local.py --browser-only`，在 Chromium headless shell 158 執行 9 個 spec，共 68 項通過。首次執行的「我的報名」案例因模擬報名資料漏了 `closedAt` 而中止，補上真實 API 會提供的欄位後，修正後的兩輪全數通過。 [首次執行與失敗證據](JoinPal-PLAYWRIGHT-REGRESSION-local-20261204-010136-20fdc6.md)

## 執行指令

- Playwright 模擬 API 回歸，工作目錄 `code\frontend`，指令 `npm.cmd run test:browser`
