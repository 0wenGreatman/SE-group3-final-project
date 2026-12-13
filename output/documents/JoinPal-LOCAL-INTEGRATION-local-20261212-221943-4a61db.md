# JoinPal 本機整合測試報告

**執行結果 `FAIL`。**

- `run_id` `local-20261212-221943-4a61db`
- 時間 `2026-12-12 22:19:43 +0800` 至 `2026-12-12 22:20:32 +0800`（Asia/Taipei）
- Git 基線 `72174be80c801526b61dea7ed596b559e7f72f4c`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | 結束碼 0 | 1.25 秒 | [執行紀錄](../test-runs/local-20261212-221943-4a61db/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 3.59 秒 | [執行紀錄](../test-runs/local-20261212-221943-4a61db/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.10s | 2.30 秒 | [執行紀錄](../test-runs/local-20261212-221943-4a61db/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261212-221943-4a61db/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.89 秒 | [執行紀錄](../test-runs/local-20261212-221943-4a61db/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 5 tests in 19.287s | 19.62 秒 | [執行紀錄](../test-runs/local-20261212-221943-4a61db/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 13.70 秒 | [執行紀錄](../test-runs/local-20261212-221943-4a61db/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `FAIL` | 1 failed, 341 deselected, 1 warning in 4.24s | 5.44 秒 | [執行紀錄](../test-runs/local-20261212-221943-4a61db/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.56 秒 | [執行紀錄](../test-runs/local-20261212-221943-4a61db/10.log) |

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-221943-4a61db -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k test_report_governance_history_and_notification_audience`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-221943-4a61db -f tests/local-compose.yaml down --volumes`
