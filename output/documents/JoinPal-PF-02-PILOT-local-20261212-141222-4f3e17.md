# JoinPal PF-02-PILOT 本機隔離驗收（測試計畫 v1.4）

**執行結果 `PASS`。**

- `run_id` `local-20261212-141222-4f3e17`
- 時間 `2026-12-12 14:12:22 +0800` 至 `2026-12-12 14:13:03 +0800`（Asia/Taipei）
- Git 基線 `b023d4af66afa147587c2d4071ce590cd1ffbf17`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261212-141222-4f3e17/01.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.83 秒 | [執行紀錄](../test-runs/local-20261212-141222-4f3e17/02.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 13.94 秒 | [執行紀錄](../test-runs/local-20261212-141222-4f3e17/03.log) |
| 隔離 MySQL 遷移 | `PASS` | 結束碼 0 | 3.05 秒 | [執行紀錄](../test-runs/local-20261212-141222-4f3e17/04.log) |
| 前端 build | `PASS` | 結束碼 0 | 4.74 秒 | [執行紀錄](../test-runs/local-20261212-141222-4f3e17/05.log) |
| PF-02-PILOT | `PASS` | 結束碼 0 | 13.45 秒 | [執行紀錄](../test-runs/local-20261212-141222-4f3e17/06.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.05 秒 | [執行紀錄](../test-runs/local-20261212-141222-4f3e17/07.log) |

## 執行指令

- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-141222-4f3e17 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 隔離 MySQL 遷移，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- PF-02-PILOT，工作目錄 `.`，指令 `.venv/Scripts/python.exe tests/system/pf02_pilot.py`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-141222-4f3e17 -f tests/local-compose.yaml down --volumes`

## 驗收證據

- 重跑指令 `python tests/run_person_a.py PF-02-PILOT --port 15186`。
- HTTP `http://127.0.0.1:15186` 與 Docker Compose 專用 MySQL／Mailpit。
- [approval.png](../test-runs/local-20261212-141222-4f3e17/approval.png)
- [fastapi.log](../test-runs/local-20261212-141222-4f3e17/fastapi.log)
- [http.jsonl](../test-runs/local-20261212-141222-4f3e17/http.jsonl)
- [notification-db.json](../test-runs/local-20261212-141222-4f3e17/notification-db.json)
- [offer.png](../test-runs/local-20261212-141222-4f3e17/offer.png)
- [result.json](../test-runs/local-20261212-141222-4f3e17/result.json)
