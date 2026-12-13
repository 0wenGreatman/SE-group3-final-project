# JoinPal PF-01 本機連線診斷

**執行結果 `PASS`。**

- `run_id` `local-20261211-141256-9867b6`
- 時間 `2026-12-11 14:12:56 +0800` 至 `2026-12-11 14:14:19 +0800`（Asia/Taipei）
- Git 基線 `3b4a5c562b0e98db8f272d1bc09b6becaecb8aaf`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Docker context | `PASS` | 結束碼 0 | 0.14 秒 | [執行紀錄](../test-runs/local-20261211-141256-9867b6/01.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.61 秒 | [執行紀錄](../test-runs/local-20261211-141256-9867b6/02.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.30 秒 | [執行紀錄](../test-runs/local-20261211-141256-9867b6/03.log) |
| Isolated MySQL migrate | `PASS` | 結束碼 0 | 2.39 秒 | [執行紀錄](../test-runs/local-20261211-141256-9867b6/04.log) |
| no-db-new-connections | `PASS` | Diagnostic data collected | — | — |
| state-larger-backlog | `PASS` | Diagnostic data collected | — | — |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.30 秒 | [執行紀錄](../test-runs/local-20261211-141256-9867b6/07.log) |

## 執行指令

- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261211-141256-9867b6 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- Isolated MySQL migrate，工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m app.cli migrate`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261211-141256-9867b6 -f tests/local-compose.yaml down --volumes`

Plan v1.4. Read-only diagnostic using seeded isolated MySQL.

Command: `python output/test-runs/pf01-connection-diag.py --controls`

- [Diagnostic code](../test-runs/pf01-connection-diag.py)
- [Raw evidence](../test-runs/local-20261211-141256-9867b6/)
- no-db-new-connections [Client](../test-runs/local-20261211-141256-9867b6/no-db-new-connections/client.jsonl) [TCP/ASGI](../test-runs/local-20261211-141256-9867b6/no-db-new-connections/server.jsonl) [Pool](../test-runs/local-20261211-141256-9867b6/no-db-new-connections/pool.jsonl)
- state-larger-backlog [Client](../test-runs/local-20261211-141256-9867b6/state-larger-backlog/client.jsonl) [TCP/ASGI](../test-runs/local-20261211-141256-9867b6/state-larger-backlog/server.jsonl) [Pool](../test-runs/local-20261211-141256-9867b6/state-larger-backlog/pool.jsonl)

## 結果

沿用第一輪的 20、45、90、150 次／秒、每組共 1,790 筆請求與 10 秒觀測上限。資料仍為 200 筆活動及 1,000 個虛構工作階段。兩組皆使用 Windows 預設 Proactor 及 Uvicorn HttpToolsProtocol。

| 對照 | 1225 連線拒絕 | 10 秒內回 200、讀完回應 | App 池最大借出 | 連線取得的最高區間 P95 |
| --- | ---: | ---: | ---: | ---: |
| 測試專用空回應，每次新建 TCP，backlog 設定 2,048 | 0 | 1,790 | 1 | 0.156 秒 |
| /api/state，backlog 設定 32,767 | 1,510 | 73 | 15 | 3.687 秒 |

空回應在同一程序的測試專用 ASGI 路徑產生，省略正常路由與 SQL，停用連線重用；最大事件迴圈延後為 0.016 秒。App 池仍有啟動／健康檢查及背景 worker 的少量活動。正常 `/api/state` 在擴大 backlog 後於負載第 9.469 秒再現首筆拒絕，與預設 backlog 的第 9.609 秒相近。最大事件迴圈延後為 2.110 秒，且 App 池達 15 條。調大設定值未呈現改善，Windows 的實際等待佇列深度仍未直接測得。

兩輪證據把問題縮小到本機處理真實 HTTP 工作負載時的壅塞。記憶體內空回應有足夠的 TCP 接納能力。不同事件迴圈使連線拒絕與 HTTP 逾時的比例改變，真實路徑仍有大量逾時。各因素的個別貢獻，包括 SQL、資料序列化、事件迴圈與 Windows 佇列，仍待進一步剖析。完整 PF-01 門檻仍待有效量測。 [逐階原始彙總](../test-runs/local-20261211-141256-9867b6/result.json) · [第一次診斷](JoinPal-PF-01-CONNECTION-DIAG-local-20261211-141013-470301.md)
