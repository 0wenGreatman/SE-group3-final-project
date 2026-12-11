# JoinPal 人員 B 隔離雲端前置盤點

**執行結果 `BLOCKED`。**

- 計畫 v1.4（2026-12-09）§2、§6～8，Git 基線 `2a679cf99d06064bafeeb2cb9e46f10fef7de33c`。
- `run_id` `cloud-preflight-20261210-212754-bd473f`，時間 `2026-12-10 21:27:54 +0800` 至 `2026-12-10 21:27:55 +0800`。
- 隔離 Cloud Run URL、修訂版、映像 digest、Cloud SQL 來源與獨立還原目的地均待確認。
- 盤點指令 `Get-Command gcloud,cloud-sql-proxy`、`git ls-files deploy/gcp .github/workflows/cloud-run.yml`，另查 `JOINPAL_SMOKE_URL` 與 `JOINPAL_SMOKE_ID_TOKEN` 是否存在。本次工作階段找不到 CLI 或目標設定。雲端 HTTP、負載及還原請求數均為 0。 [去敏盤點結果](../test-runs/cloud-preflight-20261210-212754-bd473f/preflight.json)

| 案例 | 狀態 | 所需資源與判定 |
| --- | --- | --- |
| SMK-01～03 | `BLOCKED` | 隔離 HTTPS 入口、專案／服務／區域／修訂版及映像 digest，須證明 URL 對應指定修訂版並使用隔離 Cloud SQL。私有服務需可取得具有呼叫權限的身分權杖。以 `node --test tests/smoke/deployment.test.mjs` 檢查 API／MySQL、首頁／模組及訪客快照，三項須同輪成功。 |
| SYS-04 | `BLOCKED` | 隔離來源 Cloud SQL、備份讀取與展示前備份建立權限、獨立 SQL 還原目的地及對應隔離 App，另需可查詢與比對的測試帳號、資料、展示時間及模擬故障點。核對每日成功備份、展示前備份與至少 14 天保留。RPO 以故障點減實際可復原資料點，須 ≤24 小時。RTO 以啟動還原至登入、查詢、報名實測皆可用計算，須 ≤30 分鐘。此輪沒有 RPO／RTO 實測值。 |
| PF-01 隔離雲端主要輪次 | `BLOCKED` | 通過冒煙的修訂版、專用可寫測試資料庫及對帳／監控讀取權限，另需 200 筆活動、1,000 個測試身分與可對齊的時鐘。與 A 的 PF-02 同輪協調後執行。 |
| ST-01／04／05／06 隔離雲端複測 | `BLOCKED` | 同一已確認的隔離 App／MySQL、可寫入虛構資料、蒐集監控及 SQL 對帳的權限。共用環境須與 A 的 SYS-03 分時。 |

公開站的歷史部署文件記載每日保留七份，且曾有成功的隨選備份。當前隔離環境的每日備份與保留設定仍待取證。 [歷史部署紀錄](../../deploy/gcp/DEPLOYMENT-2026-11-11.md)
