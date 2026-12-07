# JoinPal IT-07 本機整合初次執行報告

**執行結果 `BLOCKED`。**

- `run_id` `local-20261206-231216-085227`
- 時間 `2026-12-06 23:12:16 +0800` 至 `2026-12-06 23:12:37 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區乾淨
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.75 秒 | [執行紀錄](../test-runs/local-20261206-231216-085227/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 6.39 秒 | [執行紀錄](../test-runs/local-20261206-231216-085227/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 5.13s | 7.47 秒 | [執行紀錄](../test-runs/local-20261206-231216-085227/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.17 秒 | [執行紀錄](../test-runs/local-20261206-231216-085227/05.log) |
| Docker 引擎 | `BLOCKED` | 結束碼 1 | 4.41 秒 | [執行紀錄](../test-runs/local-20261206-231216-085227/06.log) |
| 資料庫 schema（IT-12） | `BLOCKED` | 本機 Docker 引擎無法連線 | — | — |
| 後端 MySQL／Mailpit 整合（篩選案例） | `BLOCKED` | 本機 Docker 引擎無法連線 | — | — |

## 阻塞原因

前端單元、build 和後端隔離測試通過。本機 Docker Desktop Linux 引擎的具名管道尚未建立，IT-07 與 schema 驗證受阻。啟動 Docker Desktop 並確認可連線後，已另開一輪重跑。 [Docker 錯誤紀錄](../test-runs/local-20261206-231216-085227/06.log) · [IT-07 重跑報告](JoinPal-LOCAL-INTEGRATION-local-20261206-231336-5f1037.md)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
