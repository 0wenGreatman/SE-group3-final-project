# JoinPal ST-01 隔離雲端複測 預熱複測（測試計畫 v1.4）

**執行結果 `PASS`。**

- `run_id` `local-20261212-161212-798f7e`
- 時間 `2026-12-12 16:12:12 +0800` 至 `2026-12-12 16:14:33 +0800`（Asia/Taipei）
- Git 基線 `ffce6754d7fb92d0afe87cdb8232c65280892f08`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 預熱兩個隔離 Cloud Run 執行個體 | `PASS` | 結束碼 0 | 29.08 秒 | [執行紀錄](../test-runs/local-20261212-161212-798f7e/01.log) |
| ST-01 | `PASS` | 1 子案例，修訂版 joinpal-final-qa-00002-nvv | — | — |
| 恢復隔離 Cloud Run 原本的最低執行個體設定 | `PASS` | 結束碼 0 | 5.09 秒 | [執行紀錄](../test-runs/local-20261212-161212-798f7e/03.log) |

## 執行指令

- 預熱兩個隔離 Cloud Run 執行個體，工作目錄 `.`，指令 `gcloud.cmd run services update joinpal-final-qa --project=project-663e79c1-6672-4984-baf --region=asia-east1 --quiet --min=2`
- 恢復隔離 Cloud Run 原本的最低執行個體設定，工作目錄 `.`，指令 `gcloud.cmd run services update joinpal-final-qa --project=project-663e79c1-6672-4984-baf --region=asia-east1 --quiet --min=default`

- 重跑指令 `python tests/system/st_cloud.py ST-01 --warm`。
- [http.jsonl](../test-runs/local-20261212-161212-798f7e/http.jsonl)
- [reconciliation.json](../test-runs/local-20261212-161212-798f7e/reconciliation.json)
- [result.json](../test-runs/local-20261212-161212-798f7e/result.json)
- [transport.json](../test-runs/local-20261212-161212-798f7e/transport.json)
