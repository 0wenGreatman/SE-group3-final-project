# JoinPal AT-06 取消、遞補與活動管理整合基線報告

**執行結果 `PASS`。**

- `run_id` `local-20261207-143852-74ff04`
- 時間 `2026-12-07 14:38:52 +0800` 至 `2026-12-07 14:40:37 +0800`（Asia/Taipei）
- Git 基線 `a0df6351619c659625f91d956498f3f66f8b945e`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.03 秒 | [執行紀錄](../test-runs/local-20261207-143852-74ff04/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 5.31 秒 | [執行紀錄](../test-runs/local-20261207-143852-74ff04/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.50s | 2.31 秒 | [執行紀錄](../test-runs/local-20261207-143852-74ff04/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.08 秒 | [執行紀錄](../test-runs/local-20261207-143852-74ff04/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.58 秒 | [執行紀錄](../test-runs/local-20261207-143852-74ff04/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 19.468s | 19.70 秒 | [執行紀錄](../test-runs/local-20261207-143852-74ff04/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.41 秒 | [執行紀錄](../test-runs/local-20261207-143852-74ff04/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 49 passed, 242 deselected, 1 warning in 62.38s (0:01:02) | 63.97 秒 | [執行紀錄](../test-runs/local-20261207-143852-74ff04/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.14 秒 | [執行紀錄](../test-runs/local-20261207-143852-74ff04/10.log) |

## 整合基線結果

篩選 49 項案例全數通過。範圍包含 48／24 小時邊界、取消事件與取消申請、候補保留及競合、報名歷史、主辦與共辦管理授權，以及相關寫入回滾。前端單元 32 項、後端單元與隔離 56 項、schema 4 項也通過。另有 242 項未選入及一則既有 TestClient 棄用警告。 [執行紀錄](../test-runs/local-20261207-143852-74ff04/09.log)

## 執行指令

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --backend-k 'test_registrations or test_hosting or test_cohost_week_three_permissions or test_registration_write_failures'
```

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-143852-74ff04 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "test_registrations or test_hosting or test_cohost_week_three_permissions or test_registration_write_failures"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261207-143852-74ff04 -f tests/local-compose.yaml down --volumes`
