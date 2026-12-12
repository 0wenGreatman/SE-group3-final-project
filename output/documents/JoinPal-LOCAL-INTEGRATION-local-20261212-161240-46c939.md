# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261212-161240-46c939`
- 時間 `2026-12-12 16:12:40 +0800` 至 `2026-12-12 16:19:03 +0800`（Asia/Taipei）
- Git 基線 `ffce6754d7fb92d0afe87cdb8232c65280892f08`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | 結束碼 0 | 1.42 秒 | [執行紀錄](../test-runs/local-20261212-161240-46c939/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 3.51 秒 | [執行紀錄](../test-runs/local-20261212-161240-46c939/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.47s | 2.49 秒 | [執行紀錄](../test-runs/local-20261212-161240-46c939/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.08 秒 | [執行紀錄](../test-runs/local-20261212-161240-46c939/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.38 秒 | [執行紀錄](../test-runs/local-20261212-161240-46c939/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 5 tests in 19.536s | 19.81 秒 | [執行紀錄](../test-runs/local-20261212-161240-46c939/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.59 秒 | [執行紀錄](../test-runs/local-20261212-161240-46c939/08.log) |
| 後端 MySQL／Mailpit 整合（IT-01～12 既有案例） | `PASS` | 341 passed, 1 warning in 339.09s (0:05:39) | 341.62 秒 | [執行紀錄](../test-runs/local-20261212-161240-46c939/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.38 秒 | [執行紀錄](../test-runs/local-20261212-161240-46c939/10.log) |

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-161240-46c939 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（IT-01～12 既有案例），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-161240-46c939 -f tests/local-compose.yaml down --volumes`
