# JoinPal ST-05／06 隔離雲端 300 人第 2 輪

**執行結果 `FAIL`。**

- `run_id` `local-20261213-121009-bc3cfa`
- 時間 `2026-12-13 12:10:09 +0800` 至 `2026-12-13 12:13:33 +0800`（Asia/Taipei）
- Git 基線 `2651684eeafd21bc53767f8811e71acae8a5af11`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| ST-05 | `FAIL` | 3277 筆，58.875 秒，停止原因 rolling_30s_fail_rate_at_least_5_percent | — | — |
| ST-06 恢復探測 | `PASS` | 第二次成功 30.985 秒；正式判定另含乾淨資料 PF 複跑 | — | — |

## 執行指令


- 重跑指令 `python tests/system/st56.py --cloud-run st300r2c --users 300 --round 2`。使用全新的等價驗收資料庫。
- [environment.json](../test-runs/local-20261213-121009-bc3cfa/environment.json)
- [http.jsonl](../test-runs/local-20261213-121009-bc3cfa/http.jsonl)
- [locust_exceptions.csv](../test-runs/local-20261213-121009-bc3cfa/locust_exceptions.csv)
- [locust_failures.csv](../test-runs/local-20261213-121009-bc3cfa/locust_failures.csv)
- [locust_stats.csv](../test-runs/local-20261213-121009-bc3cfa/locust_stats.csv)
- [locust_stats_history.csv](../test-runs/local-20261213-121009-bc3cfa/locust_stats_history.csv)
- [reconciliation.json](../test-runs/local-20261213-121009-bc3cfa/reconciliation.json)
- [recovery.json](../test-runs/local-20261213-121009-bc3cfa/recovery.json)
- [resources.jsonl](../test-runs/local-20261213-121009-bc3cfa/resources.jsonl)
- [result.json](../test-runs/local-20261213-121009-bc3cfa/result.json)
- [seed.json](../test-runs/local-20261213-121009-bc3cfa/seed.json)
- [sql-proxy.log](../test-runs/local-20261213-121009-bc3cfa/sql-proxy.log)
- [timeline.json](../test-runs/local-20261213-121009-bc3cfa/timeline.json)
