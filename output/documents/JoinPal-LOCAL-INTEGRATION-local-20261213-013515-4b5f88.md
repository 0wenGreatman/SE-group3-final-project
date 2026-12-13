# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261213-013515-4b5f88`
- 時間 `2026-12-13 01:35:15 +0800` 至 `2026-12-13 01:40:11 +0800`（Asia/Taipei）
- Git 基線 `56902c8dcd7d11ccc601ed1292a25b5eff1ab84a`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | 結束碼 0 | 1.28 秒 | [執行紀錄](../test-runs/local-20261213-013515-4b5f88/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 3.25 秒 | [執行紀錄](../test-runs/local-20261213-013515-4b5f88/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.09s | 1.95 秒 | [執行紀錄](../test-runs/local-20261213-013515-4b5f88/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.08 秒 | [執行紀錄](../test-runs/local-20261213-013515-4b5f88/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.34 秒 | [執行紀錄](../test-runs/local-20261213-013515-4b5f88/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 5 tests in 18.882s | 19.14 秒 | [執行紀錄](../test-runs/local-20261213-013515-4b5f88/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.61 秒 | [執行紀錄](../test-runs/local-20261213-013515-4b5f88/08.log) |
| 後端 MySQL／Mailpit 整合（IT-01～12 既有案例） | `PASS` | 342 passed, 1 warning in 254.48s (0:04:14) | 256.78 秒 | [執行紀錄](../test-runs/local-20261213-013515-4b5f88/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.88 秒 | [執行紀錄](../test-runs/local-20261213-013515-4b5f88/10.log) |

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261213-013515-4b5f88 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（IT-01～12 既有案例），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261213-013515-4b5f88 -f tests/local-compose.yaml down --volumes`
