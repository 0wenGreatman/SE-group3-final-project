# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261204-004203-46b1df`
- 時間 `2026-12-04 00:42:03 +0800` 至 `2026-12-04 00:52:21 +0800`（Asia/Taipei）
- Git 基線 `9792ab9389994fcd9964eaf4a02fcf511e0d8ca2`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md) §2、§4、§7

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.19 秒 | [執行紀錄](../test-runs/local-20261204-004203-46b1df/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 17.62 秒 | [執行紀錄](../test-runs/local-20261204-004203-46b1df/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.56s | 8.86 秒 | [執行紀錄](../test-runs/local-20261204-004203-46b1df/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261204-004203-46b1df/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 1.14 秒 | [執行紀錄](../test-runs/local-20261204-004203-46b1df/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 165.424s | 165.67 秒 | [執行紀錄](../test-runs/local-20261204-004203-46b1df/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 41.28 秒 | [執行紀錄](../test-runs/local-20261204-004203-46b1df/08.log) |
| 後端 MySQL／Mailpit 整合（IT-01～12 既有案例） | `PASS` | 254 passed, 1 warning in 374.48s (0:06:14) | 379.70 秒 | [執行紀錄](../test-runs/local-20261204-004203-46b1df/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.12 秒 | [執行紀錄](../test-runs/local-20261204-004203-46b1df/10.log) |

本次共 346 個案例通過，另完成前端 build。後端整合有 1 則 Starlette TestClient／httpx 棄用警告。此輪重跑既有案例，測試計畫中列為待補的規格差異與真實堆疊 `AT-01` 仍待個別取證。

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -q --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261204-004203-46b1df -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（IT-01～12 既有案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -q --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261204-004203-46b1df -f tests/local-compose.yaml down --volumes`
