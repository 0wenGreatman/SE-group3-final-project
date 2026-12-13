# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261213-123726-051944`
- 時間 `2026-12-13 12:37:26 +0800` 至 `2026-12-13 12:42:57 +0800`（Asia/Taipei）
- Git 基線 `2651684eeafd21bc53767f8811e71acae8a5af11`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | 結束碼 0 | 1.67 秒 | [執行紀錄](../test-runs/local-20261213-123726-051944/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 4.03 秒 | [執行紀錄](../test-runs/local-20261213-123726-051944/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.17s | 2.25 秒 | [執行紀錄](../test-runs/local-20261213-123726-051944/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.08 秒 | [執行紀錄](../test-runs/local-20261213-123726-051944/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.36 秒 | [執行紀錄](../test-runs/local-20261213-123726-051944/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 5 tests in 19.464s | 19.73 秒 | [執行紀錄](../test-runs/local-20261213-123726-051944/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.72 秒 | [執行紀錄](../test-runs/local-20261213-123726-051944/08.log) |
| 後端 MySQL／Mailpit 整合（IT-01～12 既有案例） | `PASS` | 342 passed, 1 warning in 287.46s (0:04:47) | 289.88 秒 | [執行紀錄](../test-runs/local-20261213-123726-051944/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.03 秒 | [執行紀錄](../test-runs/local-20261213-123726-051944/10.log) |

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261213-123726-051944 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（IT-01～12 既有案例），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261213-123726-051944 -f tests/local-compose.yaml down --volumes`
