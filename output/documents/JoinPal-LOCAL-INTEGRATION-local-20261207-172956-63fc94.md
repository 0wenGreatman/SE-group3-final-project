# JoinPal 本機整合測試報告

**執行結果 `FAIL`。**

- `run_id` `local-20261207-172956-63fc94`
- 時間 `2026-12-07 17:29:56 +0800` 至 `2026-12-07 17:30:05 +0800`（Asia/Taipei）
- Git 基線 `d08d5d18305e09e6cb30df429c7d968764a78681`，工作區乾淨
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.14.3
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.60 秒 | [執行紀錄](../test-runs/local-20261207-172956-63fc94/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 6.00 秒 | [執行紀錄](../test-runs/local-20261207-172956-63fc94/02.log) |
| 後端單元與隔離（UT-04） | `FAIL` | 結束碼 1 | 0.13 秒 | [執行紀錄](../test-runs/local-20261207-172956-63fc94/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261207-172956-63fc94/05.log) |
| Docker 引擎 | `BLOCKED` | 結束碼 1 | 0.97 秒 | [執行紀錄](../test-runs/local-20261207-172956-63fc94/06.log) |
| 資料庫 schema（IT-12） | `BLOCKED` | 本機 Docker 引擎無法連線 | — | — |
| 後端 MySQL／Mailpit 整合（篩選案例） | `BLOCKED` | 本機 Docker 引擎無法連線 | — | — |

## AT-08 基線初次執行

根目錄虛擬環境缺少 pytest，且受限執行程序無法存取 Docker named pipe，因此本輪未執行後端 MySQL／Mailpit 整合案例。改用專案的後端虛擬環境並連上本機 Docker 後，36 項篩選整合案例全數通過。 [後端基線重跑](JoinPal-LOCAL-INTEGRATION-local-20261207-173024-f6fd81.md)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/docker_engine info --format {{.ServerVersion}}`
