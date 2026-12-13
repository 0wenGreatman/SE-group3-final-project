# JoinPal PF-02-PILOT 隔離雲端複測（測試計畫 v1.4）

**執行結果 `FAIL`。**

- `run_id` `local-20261212-141506-ffd3ad`
- 時間 `2026-12-12 14:15:06 +0800` 至 `2026-12-12 14:15:49 +0800`（Asia/Taipei）
- Git 基線 `b023d4af66afa147587c2d4071ce590cd1ffbf17`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| PF-02-PILOT | `FAIL` | 2 子案例，修訂版 joinpal-final-qa-00001-bvq | — | — |

## 執行指令


- 重跑指令 `python tests/system/st_cloud.py PF-02-PILOT`。
- [approval.png](../test-runs/local-20261212-141506-ffd3ad/approval.png)
- [http.jsonl](../test-runs/local-20261212-141506-ffd3ad/http.jsonl)
- [notification-db.json](../test-runs/local-20261212-141506-ffd3ad/notification-db.json)
- [result.json](../test-runs/local-20261212-141506-ffd3ad/result.json)
