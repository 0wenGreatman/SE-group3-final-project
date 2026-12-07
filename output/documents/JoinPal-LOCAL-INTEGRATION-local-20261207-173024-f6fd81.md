# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261207-173024-f6fd81`
- 時間 `2026-12-07 17:30:24 +0800` 至 `2026-12-07 17:31:56 +0800`（Asia/Taipei）
- Git 基線 `d08d5d18305e09e6cb30df429c7d968764a78681`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.58 秒 | [執行紀錄](../test-runs/local-20261207-173024-f6fd81/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 5.34 秒 | [執行紀錄](../test-runs/local-20261207-173024-f6fd81/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.60s | 2.89 秒 | [執行紀錄](../test-runs/local-20261207-173024-f6fd81/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261207-173024-f6fd81/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.67 秒 | [執行紀錄](../test-runs/local-20261207-173024-f6fd81/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 25.493s | 25.75 秒 | [執行紀錄](../test-runs/local-20261207-173024-f6fd81/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 18.25 秒 | [執行紀錄](../test-runs/local-20261207-173024-f6fd81/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 36 passed, 255 deselected, 1 warning in 31.06s | 34.20 秒 | [執行紀錄](../test-runs/local-20261207-173024-f6fd81/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.14 秒 | [執行紀錄](../test-runs/local-20261207-173024-f6fd81/10.log) |

## AT-08 後端基線

`test_moderation.py`、`test_governance.py` 與 `test_week_two_gaps.py` 的 36 項相關整合測試通過。篩選涵蓋檢舉與結案、Admin 刪文及重發拒絕、選項維護、下架及稽核、會員更正與授權。既有下架整合案例查到 MySQL 仍有原報名，未查下架後原參與者本人是否可讀取該筆報名。 [首次基線報告](JoinPal-LOCAL-INTEGRATION-local-20261207-172956-63fc94.md) · [整合執行日誌](../test-runs/local-20261207-173024-f6fd81/09.log)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-173024-f6fd81 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "(test_moderation and not reopen and not successor) or (test_governance and (takedown or governance_direct_api_auth_matrix)) or (test_week_two_gaps and admin)"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-173024-f6fd81 -f tests/local-compose.yaml down --volumes`
