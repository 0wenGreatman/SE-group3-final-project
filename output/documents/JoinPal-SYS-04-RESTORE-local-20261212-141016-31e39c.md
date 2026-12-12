# JoinPal SYS-04 隔離 Cloud SQL 還原（測試計畫 v1.4）

**執行結果 `BLOCKED`。**

- `run_id` `local-20261212-141016-31e39c`
- 時間 `2026-12-12 14:10:16 +0800` 至 `2026-12-12 14:26:51 +0800`（Asia/Taipei）
- Git 基線 `b023d4af66afa147587c2d4071ce590cd1ffbf17`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 部署獨立還原 App | `PASS` | 結束碼 0 | 69.80 秒 | [執行紀錄](../test-runs/local-20261212-141016-31e39c/01.log) |
| SYS-04 還原演練 | `PASS` | {'login': True, 'query': True, 'registration': True, 'restored_snapshot': True, 'registration_db': True, 'retention': True, 'rpo': True, 'rto': True} | — | — |
| SYS-04 每日自動備份 | `BLOCKED` | 已設每日排程，待第一份自動備份可查 | — | — |
| SYS-04 展示前備份 | `BLOCKED` | 展示時間待確認；本輪已完成演練用隨選備份 | — | — |

## 執行指令

- 部署獨立還原 App，工作目錄 `.`，指令 `pwsh -NoProfile -File deploy\gcp\setup-acceptance.ps1 -Stage Deploy -RestoreTarget -Commit b023d4af66afa147587c2d4071ce590cd1ffbf17`

- [還原與對帳證據](../test-runs/local-20261212-141016-31e39c/restore.json)
- 重跑指令 `python tests/system/sys04_cloud.py`。來源及可覆寫的獨立還原目的地需先就緒。
