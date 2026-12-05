# JoinPal Playwright Chromium Regression

**執行結果 `FAIL`。**

- `run_id` `local-20261204-010136-20fdc6`
- 時間 `2026-12-04 01:01:36 +0800` 至 `2026-12-04 01:02:45 +0800`（Asia/Taipei）
- Git 基線 `9792ab9389994fcd9964eaf4a02fcf511e0d8ca2`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md) §2、§4、§7
- 完整執行紀錄保存在產出報告的工作區。pytest 紀錄含個別案例名稱與狀態。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Playwright Chromium mocked API regression | `FAIL` | 67 passed (1.1m) | 68.77 秒 | [執行紀錄](../test-runs/local-20261204-010136-20fdc6/01.log) |

68 個案例中有 1 個失敗。「我的報名」測試資料遺漏 `/api/state` 報名紀錄的 `closedAt` 欄位，開啟頁面時出現 `RangeError: Invalid time value`。 [失敗 trace](../test-runs/local-20261204-010136-20fdc6/registrations-trace.zip)

## 執行指令

- Playwright Chromium mocked API regression，工作目錄 `code\frontend`，指令 `npm.cmd run test:browser`
