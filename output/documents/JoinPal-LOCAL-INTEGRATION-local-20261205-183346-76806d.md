# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261205-183346-76806d`
- 時間 `2026-12-05 18:33:46 +0800` 至 `2026-12-05 18:35:18 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 2.20 秒 | [執行紀錄](../test-runs/local-20261205-183346-76806d/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 11.97 秒 | [執行紀錄](../test-runs/local-20261205-183346-76806d/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 2.65s | 4.61 秒 | [執行紀錄](../test-runs/local-20261205-183346-76806d/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.22 秒 | [執行紀錄](../test-runs/local-20261205-183346-76806d/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 1.36 秒 | [執行紀錄](../test-runs/local-20261205-183346-76806d/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 36.930s | 37.39 秒 | [執行紀錄](../test-runs/local-20261205-183346-76806d/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 18.00 秒 | [執行紀錄](../test-runs/local-20261205-183346-76806d/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 1 passed, 269 deselected, 1 warning in 10.69s | 13.05 秒 | [執行紀錄](../test-runs/local-20261205-183346-76806d/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.59 秒 | [執行紀錄](../test-runs/local-20261205-183346-76806d/10.log) |

## 複驗範圍

本次使用新的隔離資料庫，只選取 `test_concurrent_cancel_and_apply_leave_no_active_registration`，結果為 1 項通過，其他 269 個後端案例未入選。複驗中並行登入與取消／報名競合斷言均通過。完整套件曾在並行登入收到 `503`，該結果另見完整報告。 [合併版完整整合報告](JoinPal-LOCAL-INTEGRATION-local-20261205-182212-68a451.md)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-183346-76806d -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k concurrent_cancel_and_apply_leave_no_active_registration`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-183346-76806d -f tests/local-compose.yaml down --volumes`
