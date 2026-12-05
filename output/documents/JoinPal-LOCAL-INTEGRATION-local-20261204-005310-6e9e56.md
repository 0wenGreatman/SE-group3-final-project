# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261204-005310-6e9e56`
- 時間 `2026-12-04 00:53:10 +0800` 至 `2026-12-04 00:54:01 +0800`（Asia/Taipei）
- Git 基線 `9792ab9389994fcd9964eaf4a02fcf511e0d8ca2`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md) §2、§4、§7
- 完整執行紀錄保存在產出報告的工作區。pytest 紀錄含個別案例名稱與狀態。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.27 秒 | [執行紀錄](../test-runs/local-20261204-005310-6e9e56/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 6.42 秒 | [執行紀錄](../test-runs/local-20261204-005310-6e9e56/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.61s | 2.75 秒 | [執行紀錄](../test-runs/local-20261204-005310-6e9e56/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.12 秒 | [執行紀錄](../test-runs/local-20261204-005310-6e9e56/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 1.33 秒 | [執行紀錄](../test-runs/local-20261204-005310-6e9e56/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 18.185s | 18.44 秒 | [執行紀錄](../test-runs/local-20261204-005310-6e9e56/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.34 秒 | [執行紀錄](../test-runs/local-20261204-005310-6e9e56/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 2 passed, 252 deselected, 1 warning in 7.33s | 8.42 秒 | [執行紀錄](../test-runs/local-20261204-005310-6e9e56/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.05 秒 | [執行紀錄](../test-runs/local-20261204-005310-6e9e56/10.log) |

## 複驗範圍

本次複驗 Windows 執行入口、schema 容器清理與 Mailpit 取信。以無法連線的本機 HTTP 代理執行兩個 Mailpit 案例，兩項皆通過，另外 252 個後端整合案例未選入本次執行。 [本輪完整整合報告](JoinPal-LOCAL-INTEGRATION-local-20261204-004203-46b1df.md)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261204-005310-6e9e56 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "registration_smtp_verification_cookie_and_password_reset or resend_cooldown_revokes_old_token_and_email_is_case_insensitive"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261204-005310-6e9e56 -f tests/local-compose.yaml down --volumes`
