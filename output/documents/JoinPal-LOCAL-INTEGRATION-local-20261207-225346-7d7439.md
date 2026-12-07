# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261207-225346-7d7439`
- 時間 `2026-12-07 22:53:46 +0800` 至 `2026-12-07 22:56:27 +0800`（Asia/Taipei）
- Git 基線 `e4bf02076ef63ca91fd4319cf8ca228d5f8f3245`，工作區乾淨
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 35 | 2.22 秒 | [執行紀錄](../test-runs/local-20261207-225346-7d7439/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 8.81 秒 | [執行紀錄](../test-runs/local-20261207-225346-7d7439/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 4.11s | 6.78 秒 | [執行紀錄](../test-runs/local-20261207-225346-7d7439/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261207-225346-7d7439/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 1.26 秒 | [執行紀錄](../test-runs/local-20261207-225346-7d7439/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 5 tests in 24.351s | 24.61 秒 | [執行紀錄](../test-runs/local-20261207-225346-7d7439/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.59 秒 | [執行紀錄](../test-runs/local-20261207-225346-7d7439/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 43 passed, 256 deselected, 1 warning in 101.00s (0:01:41) | 103.83 秒 | [執行紀錄](../test-runs/local-20261207-225346-7d7439/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.38 秒 | [執行紀錄](../test-runs/local-20261207-225346-7d7439/10.log) |

## AT-09 後端基線

MySQL／Mailpit 的治理、提名資格與本人同意、移轉、接任權限和共辦整合共 43 項通過。也通過前端單元 35 項、後端隔離 56 項及 schema 5 項。 [整合日誌](../test-runs/local-20261207-225346-7d7439/09.log)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-225346-7d7439 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "test_governance or (test_moderation and (nomination or nominee or transfer or successor)) or test_cohost_week_three_permissions"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-225346-7d7439 -f tests/local-compose.yaml down --volumes`
