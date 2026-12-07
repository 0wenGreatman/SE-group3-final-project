# JoinPal AT-05 帳號與郵件整合基線報告

**執行結果 `PASS`。**

- `run_id` `local-20261207-142731-0a48dc`
- 時間 `2026-12-07 14:27:31 +0800` 至 `2026-12-07 14:29:06 +0800`（Asia/Taipei）
- Git 基線 `a0df6351619c659625f91d956498f3f66f8b945e`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.34 秒 | [執行紀錄](../test-runs/local-20261207-142731-0a48dc/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 5.23 秒 | [執行紀錄](../test-runs/local-20261207-142731-0a48dc/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.34s | 2.36 秒 | [執行紀錄](../test-runs/local-20261207-142731-0a48dc/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261207-142731-0a48dc/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.58 秒 | [執行紀錄](../test-runs/local-20261207-142731-0a48dc/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 25.825s | 26.09 秒 | [執行紀錄](../test-runs/local-20261207-142731-0a48dc/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 13.72 秒 | [執行紀錄](../test-runs/local-20261207-142731-0a48dc/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 23 passed, 268 deselected, 1 warning in 41.14s | 42.95 秒 | [執行紀錄](../test-runs/local-20261207-142731-0a48dc/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.31 秒 | [執行紀錄](../test-runs/local-20261207-142731-0a48dc/10.log) |

## IT-01 整合基線

本輪選取 23 項帳號及相鄰整合案例，全數通過。涵蓋 SMTP 註冊驗證、未驗證限制、驗證連結登出順序、憑證過期及重用、Profile 最小揭露、換信箱競合，以及重設撤銷其他登入及維持停權。前端單元 32 項、後端單元與隔離 56 項、schema 4 項也通過。另有 268 項未選入及一則既有 TestClient 棄用警告。 [pytest 執行紀錄](../test-runs/local-20261207-142731-0a48dc/09.log)

## 執行指令

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --backend-k 'test_account_verification or registration_smtp_verification or validation_unknown_fields_and_csrf or expired_verification or profile_partial or email_change or suspended_password_reset'
```

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-142731-0a48dc -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "test_account_verification or registration_smtp_verification or validation_unknown_fields_and_csrf or expired_verification or profile_partial or email_change or suspended_password_reset"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-142731-0a48dc -f tests/local-compose.yaml down --volumes`
