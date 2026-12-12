# JoinPal 本機整合測試報告

**執行結果 `BLOCKED`。**

- `run_id` `local-20261212-221829-e19ddb`
- 時間 `2026-12-12 22:18:29 +0800` 至 `2026-12-12 22:18:40 +0800`（Asia/Taipei）
- Git 基線 `72174be80c801526b61dea7ed596b559e7f72f4c`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | 結束碼 0 | 2.11 秒 | [執行紀錄](../test-runs/local-20261212-221829-e19ddb/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 4.33 秒 | [執行紀錄](../test-runs/local-20261212-221829-e19ddb/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.19s | 3.50 秒 | [執行紀錄](../test-runs/local-20261212-221829-e19ddb/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.19 秒 | [執行紀錄](../test-runs/local-20261212-221829-e19ddb/05.log) |
| Docker 引擎 | `BLOCKED` | 結束碼 1 | 0.86 秒 | [執行紀錄](../test-runs/local-20261212-221829-e19ddb/06.log) |
| 資料庫 schema（IT-12） | `BLOCKED` | 本機 Docker 引擎無法連線 | — | — |
| 後端 MySQL／Mailpit 整合（篩選案例） | `BLOCKED` | 本機 Docker 引擎無法連線 | — | — |

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
