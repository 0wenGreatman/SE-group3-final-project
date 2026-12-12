# JoinPal ST-05／06 隔離雲端 100 人第 1 輪

**執行結果 `FAIL`。**

- `run_id` `local-20261212-221222-75be6e`
- 時間 `2026-12-12 22:12:22 +0800` 至 `2026-12-12 22:14:40 +0800`（Asia/Taipei）
- Git 基線 `72174be80c801526b61dea7ed596b559e7f72f4c`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| ST-05 | `FAIL` | 0 筆，0 秒，停止原因 service_unreachable | — | — |
| ST-06 恢復探測 | `PASS` | 第二次成功 30.781 秒；正式判定另含乾淨資料 PF 複跑 | — | — |

## 執行指令


- 重跑指令 `python tests/system/st56.py --cloud-run st100a --users 100 --round 1`。使用全新的等價驗收資料庫。
- [environment.json](../test-runs/local-20261212-221222-75be6e/environment.json)
- [http.jsonl](../test-runs/local-20261212-221222-75be6e/http.jsonl)
- [locust_exceptions.csv](../test-runs/local-20261212-221222-75be6e/locust_exceptions.csv)
- [locust_failures.csv](../test-runs/local-20261212-221222-75be6e/locust_failures.csv)
- [locust_stats.csv](../test-runs/local-20261212-221222-75be6e/locust_stats.csv)
- [locust_stats_history.csv](../test-runs/local-20261212-221222-75be6e/locust_stats_history.csv)
- [reconciliation.json](../test-runs/local-20261212-221222-75be6e/reconciliation.json)
- [recovery.json](../test-runs/local-20261212-221222-75be6e/recovery.json)
- [resources.jsonl](../test-runs/local-20261212-221222-75be6e/resources.jsonl)
- [result.json](../test-runs/local-20261212-221222-75be6e/result.json)
- [seed.json](../test-runs/local-20261212-221222-75be6e/seed.json)
- [sql-proxy.log](../test-runs/local-20261212-221222-75be6e/sql-proxy.log)
- [timeline.json](../test-runs/local-20261212-221222-75be6e/timeline.json)
