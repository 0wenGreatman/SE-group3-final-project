# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261207-232910-cf5258`
- 時間 `2026-12-07 23:29:10 +0800` 至 `2026-12-07 23:30:53 +0800`（Asia/Taipei）
- Git 基線 `e4bf02076ef63ca91fd4319cf8ca228d5f8f3245`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 35 | 1.20 秒 | [執行紀錄](../test-runs/local-20261207-232910-cf5258/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 7.98 秒 | [執行紀錄](../test-runs/local-20261207-232910-cf5258/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.97s | 2.98 秒 | [執行紀錄](../test-runs/local-20261207-232910-cf5258/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.16 秒 | [執行紀錄](../test-runs/local-20261207-232910-cf5258/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.83 秒 | [執行紀錄](../test-runs/local-20261207-232910-cf5258/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 5 tests in 24.714s | 25.09 秒 | [執行紀錄](../test-runs/local-20261207-232910-cf5258/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.72 秒 | [執行紀錄](../test-runs/local-20261207-232910-cf5258/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 26 passed, 273 deselected, 1 warning in 49.67s | 51.75 秒 | [執行紀錄](../test-runs/local-20261207-232910-cf5258/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.31 秒 | [執行紀錄](../test-runs/local-20261207-232910-cf5258/10.log) |

## AT-10 邊界重驗

同一組 26 項 MySQL／Mailpit 整合案例全數通過。兩條案例在真實復開交易內固定判定時間。

- 時刻等於原訂結束時間時，復開回 HTTP 409，並保留已移轉的 Owner 與下架狀態。
- 時刻等於候補保留到期時間時，復開交易結算該筆仍在 `OFFERED` 的候補保留。結案時間等於原到期時間，報名保留取消歷史，該名候補不收到復開通知。

[整合日誌](../test-runs/local-20261207-232910-cf5258/09.log) · [邊界測試程式](../../tests/backend/test_moderation.py) · [初始後端基線](JoinPal-LOCAL-INTEGRATION-local-20261207-232125-f809f3.md) · [Chromium 驗收](JoinPal-AT-10-local-20261207-232713-b0bb25.md)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-232910-cf5258 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "(test_moderation and (reopen or transfer or early_close)) or (test_governance and (takedown or no_automatic_reopening))"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-232910-cf5258 -f tests/local-compose.yaml down --volumes`
