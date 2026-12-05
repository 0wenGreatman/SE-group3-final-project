# JoinPal Playwright Chromium Regression

**執行結果 `PASS`。**

- `run_id` `local-20261204-010333-7ec498`
- 時間 `2026-12-04 01:03:33 +0800` 至 `2026-12-04 01:04:37 +0800`（Asia/Taipei）
- Git 基線 `9792ab9389994fcd9964eaf4a02fcf511e0d8ca2`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md) §2、§4、§7
- 完整執行紀錄保存在產出報告的工作區。pytest 紀錄含個別案例名稱與狀態。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Playwright Chromium mocked API regression | `PASS` | 68 passed (1.0m) | 63.64 秒 | [執行紀錄](../test-runs/local-20261204-010333-7ec498/01.log) |

## 執行指令

- Playwright Chromium mocked API regression，工作目錄 `code\frontend`，指令 `npm.cmd run test:browser`
