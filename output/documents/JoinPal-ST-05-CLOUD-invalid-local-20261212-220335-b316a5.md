# JoinPal ST-05 雲端 100 人診斷輪

- `run_id` `local-20261212-220335-b316a5`，隔離服務修訂版 `joinpal-final-qa-00002-nvv`。
- 結果 `INVALID`。此輪使用先前的 10 人預跑腳本，任務間隔仍為 1～2 秒；計畫的正式間隔為參與者 2～5 秒、主辦 4～8 秒。
- 已到 100 人，Locust 依滾動失敗率停測。維持 22.17 秒，保存 148 筆維持期樣本，其中 148 筆失敗。切換至已合併的 #78 版本以按正式工作負載重跑。
- 停載後的完整恢復與資料對帳未完成，保留本輪為診斷證據。

[逐筆結果](../test-runs/local-20261212-220335-b316a5/operations.jsonl) · [Locust 歷史](../test-runs/local-20261212-220335-b316a5/locust-native_stats_history.csv) · [停止原因與樣本統計](../test-runs/local-20261212-220335-b316a5/partial-diagnostics.json)
