# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261207-232125-f809f3`
- 時間 `2026-12-07 23:21:25 +0800` 至 `2026-12-07 23:23:12 +0800`（Asia/Taipei）
- Git 基線 `e4bf02076ef63ca91fd4319cf8ca228d5f8f3245`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 35 | 1.06 秒 | [執行紀錄](../test-runs/local-20261207-232125-f809f3/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 16.64 秒 | [執行紀錄](../test-runs/local-20261207-232125-f809f3/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 2.53s | 4.19 秒 | [執行紀錄](../test-runs/local-20261207-232125-f809f3/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.11 秒 | [執行紀錄](../test-runs/local-20261207-232125-f809f3/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 1.05 秒 | [執行紀錄](../test-runs/local-20261207-232125-f809f3/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 5 tests in 34.225s | 34.45 秒 | [執行紀錄](../test-runs/local-20261207-232125-f809f3/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 14.78 秒 | [執行紀錄](../test-runs/local-20261207-232125-f809f3/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 26 passed, 273 deselected, 1 warning in 31.79s | 33.17 秒 | [執行紀錄](../test-runs/local-20261207-232125-f809f3/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.12 秒 | [執行紀錄](../test-runs/local-20261207-232125-f809f3/10.log) |

## AT-10 初始後端基線

復開、移轉、下架及提前截止相關的 26 項 MySQL／Mailpit 案例通過。另通過前端單元 35 項、後端隔離 56 項及 schema 5 項。 [整合日誌](../test-runs/local-20261207-232125-f809f3/09.log)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-232125-f809f3 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "(test_moderation and (reopen or transfer or early_close)) or (test_governance and (takedown or no_automatic_reopening))"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-232125-f809f3 -f tests/local-compose.yaml down --volumes`
