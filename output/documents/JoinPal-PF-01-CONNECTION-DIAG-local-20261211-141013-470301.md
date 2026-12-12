# JoinPal PF-01 本機連線診斷

**執行結果 `PASS`。**

- `run_id` `local-20261211-141013-470301`
- 時間 `2026-12-11 14:10:13 +0800` 至 `2026-12-11 14:12:35 +0800`（Asia/Taipei）
- Git 基線 `3b4a5c562b0e98db8f272d1bc09b6becaecb8aaf`，工作區乾淨
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261211-141013-470301/01.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 2.03 秒 | [執行紀錄](../test-runs/local-20261211-141013-470301/02.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 11.00 秒 | [執行紀錄](../test-runs/local-20261211-141013-470301/03.log) |
| Isolated MySQL migrate | `PASS` | 結束碼 0 | 3.33 秒 | [執行紀錄](../test-runs/local-20261211-141013-470301/04.log) |
| health-default | `PASS` | Diagnostic data collected | — | — |
| state-default | `PASS` | Diagnostic data collected | — | — |
| state-selector | `PASS` | Diagnostic data collected | — | — |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.03 秒 | [執行紀錄](../test-runs/local-20261211-141013-470301/08.log) |

## 執行指令

- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261211-141013-470301 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- Isolated MySQL migrate，工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m app.cli migrate`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261211-141013-470301 -f tests/local-compose.yaml down --volumes`

Plan v1.4. Read-only diagnostic using seeded isolated MySQL.

Command: `python output/test-runs/pf01-connection-diag.py`

- [Diagnostic code](../test-runs/pf01-connection-diag.py)
- [Raw evidence](../test-runs/local-20261211-141013-470301/)
- health-default [Client](../test-runs/local-20261211-141013-470301/health-default/client.jsonl) [TCP/ASGI](../test-runs/local-20261211-141013-470301/health-default/server.jsonl) [Pool](../test-runs/local-20261211-141013-470301/health-default/pool.jsonl)
- state-default [Client](../test-runs/local-20261211-141013-470301/state-default/client.jsonl) [TCP/ASGI](../test-runs/local-20261211-141013-470301/state-default/server.jsonl) [Pool](../test-runs/local-20261211-141013-470301/state-default/pool.jsonl)
- state-selector [Client](../test-runs/local-20261211-141013-470301/state-selector/client.jsonl) [TCP/ASGI](../test-runs/local-20261211-141013-470301/state-selector/server.jsonl) [Pool](../test-runs/local-20261211-141013-470301/state-selector/pool.jsonl)

## 結果

本機 Windows 10.0.26300、Python 3.11、Uvicorn 0.54.0／HttpToolsProtocol，隔離 Compose MySQL。以 200 筆活動與 1,000 個虛構工作階段，按 20、45、90、150 次／秒共排程 1,790 筆讀取。每次使用相同負載排程和 10 秒觀測上限，伺服器進程在組間重啟。統計依排定階級分組，等待中的請求可延續到下一階。

| 端點及 Windows 事件迴圈 | 1225 連線拒絕 | 10 秒內回 200、讀完回應 | App 池最大借出 | 連線取得的最高區間 P95 |
| --- | ---: | ---: | ---: | ---: |
| /api/health，Proactor | 225 | 965 | 15 | 1.406 秒 |
| /api/state，Proactor | 1,471 | 92 | 15 | 1.766 秒 |
| /api/state，Selector | 31 | 17 | 15 | 2.000 秒 |

`/api/health` 的拒絕全出自排定 150 次／秒的樣本。`/api/state` 在預設 Proactor 的第 9.609 秒首次拒絕，當時排定 45 次／秒。其後 90 次／秒組的 526 次新 TCP 嘗試全部被拒，只有 14 次重用連線並讀完回應。Selector 使更多請求進入 TCP／HTTP，HTTP 逾時依舊。取自 Uvicorn `connection_made` 的接受數是應用程序看到的 TCP 接受回呼，資料庫取得時間也包含必要的 pre-ping 或建立連線。資料未直接量到 Windows 核心等待佇列的深度。 [逐階彙總](../test-runs/local-20261211-141013-470301/result.json)

此短測用於定位連線和處理壅塞。PF-01 的完整規模產品驗收仍待有效輪次。
