# JoinPal ST-01 隔離雲端複測 預跑（測試計畫 v1.4）

**執行結果 `PASS`。**

- `run_id` `local-20261212-141951-ec29bb`
- 時間 `2026-12-12 14:19:51 +0800` 至 `2026-12-12 14:20:15 +0800`（Asia/Taipei）
- Git 基線 `761b6ff56fb29b2c9d209fe76c3d349d014874da`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| ST-01 | `PASS` | 1 子案例，修訂版 joinpal-final-qa-00001-bvq | — | — |

## 執行指令


- 重跑指令 `python tests/system/st_cloud.py ST-01 --pilot`。
- [http.jsonl](../test-runs/local-20261212-141951-ec29bb/http.jsonl)
- [reconciliation.json](../test-runs/local-20261212-141951-ec29bb/reconciliation.json)
- [result.json](../test-runs/local-20261212-141951-ec29bb/result.json)
