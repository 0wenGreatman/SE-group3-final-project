# JoinPal IT-07 時間調查整合基線報告

**執行結果 `PASS`。**

- `run_id` `local-20261206-231336-5f1037`
- 時間 `2026-12-06 23:13:36 +0800` 至 `2026-12-06 23:15:30 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.47 秒 | [執行紀錄](../test-runs/local-20261206-231336-5f1037/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 11.36 秒 | [執行紀錄](../test-runs/local-20261206-231336-5f1037/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 2.05s | 3.67 秒 | [執行紀錄](../test-runs/local-20261206-231336-5f1037/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.24 秒 | [執行紀錄](../test-runs/local-20261206-231336-5f1037/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.89 秒 | [執行紀錄](../test-runs/local-20261206-231336-5f1037/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 30.266s | 30.75 秒 | [執行紀錄](../test-runs/local-20261206-231336-5f1037/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 12.22 秒 | [執行紀錄](../test-runs/local-20261206-231336-5f1037/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 14 passed, 256 deselected, 1 warning in 46.63s | 48.28 秒 | [執行紀錄](../test-runs/local-20261206-231336-5f1037/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 4.72 秒 | [執行紀錄](../test-runs/local-20261206-231336-5f1037/10.log) |

## IT-07 基線結果

篩選 `test_profile_polls.py` 的 14 項本機整合案例全數通過，其中 9 項涵蓋時間調查，5 項涵蓋同檔的帳號與 Profile。調查案例包括回覆隔離、建立者與 Admin 彙總、截止、跨日格點、並行回覆，以及連續建立兩份獨立草稿且無報名。前端單元 32 項、後端單元與隔離 56 項、schema 4 項也通過。 [整合案例](../../tests/backend/test_profile_polls.py#L142) · [pytest 執行紀錄](../test-runs/local-20261206-231336-5f1037/09.log) · [初次阻塞報告](JoinPal-LOCAL-INTEGRATION-local-20261206-231216-085227.md)

## 執行指令

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --backend-k 'test_profile_polls'
```

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261206-231336-5f1037 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k test_profile_polls`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261206-231336-5f1037 -f tests/local-compose.yaml down --volumes`
