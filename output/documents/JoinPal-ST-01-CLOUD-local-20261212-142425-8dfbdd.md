# JoinPal ST-01 隔離雲端複測 預熱複測（測試計畫 v1.4）

**執行結果 `FAIL`。**

- `run_id` `local-20261212-142425-8dfbdd`
- 時間 `2026-12-12 14:24:25 +0800` 至 `2026-12-12 14:26:06 +0800`（Asia/Taipei）
- Git 基線 `761b6ff56fb29b2c9d209fe76c3d349d014874da`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 預熱兩個隔離 Cloud Run 執行個體 | `PASS` | 結束碼 0 | 4.41 秒 | [執行紀錄](../test-runs/local-20261212-142425-8dfbdd/01.log) |
| ST-01 | `FAIL` | 1 子案例，修訂版 joinpal-final-qa-00001-bvq | — | — |
| 恢復隔離 Cloud Run 原本的最低執行個體設定 | `PASS` | 結束碼 0 | 5.03 秒 | [執行紀錄](../test-runs/local-20261212-142425-8dfbdd/03.log) |

## 執行指令

- 預熱兩個隔離 Cloud Run 執行個體，工作目錄 `.`，指令 `gcloud.cmd run services update joinpal-final-qa --project=project-663e79c1-6672-4984-baf --region=asia-east1 --quiet --min=2`
- 恢復隔離 Cloud Run 原本的最低執行個體設定，工作目錄 `.`，指令 `gcloud.cmd run services update joinpal-final-qa --project=project-663e79c1-6672-4984-baf --region=asia-east1 --quiet --min=default`

- 重跑指令 `python tests/system/st_cloud.py ST-01 --warm`。
- [http.jsonl](../test-runs/local-20261212-142425-8dfbdd/http.jsonl)
- [reconciliation.json](../test-runs/local-20261212-142425-8dfbdd/reconciliation.json)
- [result.json](../test-runs/local-20261212-142425-8dfbdd/result.json)
