# JoinPal ST-05／06 隔離雲端 10 人第 1 輪

**執行結果 `PASS`。**

- `run_id` `local-20261213-014510-efdc67`
- 時間 `2026-12-13 01:45:10 +0800` 至 `2026-12-13 01:46:12 +0800`（Asia/Taipei）
- Git 基線 `a83db3891b2a169e3766dbb41557636540b2cfed`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| ST-05 | `PASS` | 79 筆，30.016 秒，停止原因 完成 | — | — |
| ST-06 恢復探測 | `PASS` | 第二次成功 6.125 秒；正式判定另含乾淨資料 PF 複跑 | — | — |

## 執行指令


- 重跑指令 `python tests/system/st56.py --cloud-run stopt0 --users 100 --round 1 --pilot`。使用全新的等價驗收資料庫。
- [environment.json](../test-runs/local-20261213-014510-efdc67/environment.json)
- [http.jsonl](../test-runs/local-20261213-014510-efdc67/http.jsonl)
- [locust_exceptions.csv](../test-runs/local-20261213-014510-efdc67/locust_exceptions.csv)
- [locust_failures.csv](../test-runs/local-20261213-014510-efdc67/locust_failures.csv)
- [locust_stats.csv](../test-runs/local-20261213-014510-efdc67/locust_stats.csv)
- [locust_stats_history.csv](../test-runs/local-20261213-014510-efdc67/locust_stats_history.csv)
- [reconciliation.json](../test-runs/local-20261213-014510-efdc67/reconciliation.json)
- [recovery.json](../test-runs/local-20261213-014510-efdc67/recovery.json)
- [resources.jsonl](../test-runs/local-20261213-014510-efdc67/resources.jsonl)
- [result.json](../test-runs/local-20261213-014510-efdc67/result.json)
- [seed.json](../test-runs/local-20261213-014510-efdc67/seed.json)
- [sql-proxy.log](../test-runs/local-20261213-014510-efdc67/sql-proxy.log)
- [timeline.json](../test-runs/local-20261213-014510-efdc67/timeline.json)
