# JoinPal AT-04 簽到與分享整合基線報告

**執行結果 `PASS`。**

- `run_id` `local-20261206-233436-99dd2f`
- 時間 `2026-12-06 23:34:36 +0800` 至 `2026-12-06 23:37:45 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 2.03 秒 | [執行紀錄](../test-runs/local-20261206-233436-99dd2f/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 25.42 秒 | [執行紀錄](../test-runs/local-20261206-233436-99dd2f/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 5.72s | 12.94 秒 | [執行紀錄](../test-runs/local-20261206-233436-99dd2f/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.56 秒 | [執行紀錄](../test-runs/local-20261206-233436-99dd2f/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.88 秒 | [執行紀錄](../test-runs/local-20261206-233436-99dd2f/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 36.275s | 36.61 秒 | [執行紀錄](../test-runs/local-20261206-233436-99dd2f/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 11.41 秒 | [執行紀錄](../test-runs/local-20261206-233436-99dd2f/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 23 passed, 247 deselected, 1 warning in 91.65s (0:01:31) | 95.45 秒 | [執行紀錄](../test-runs/local-20261206-233436-99dd2f/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.72 秒 | [執行紀錄](../test-runs/local-20261206-233436-99dd2f/10.log) |

## IT-08／IT-09 基線結果

簽到、分享及相鄰案例共 23 項通過，包含簽到窗口、資格、重送、人工稽核、評價資格、作者編刪及公開看板遮罩。前端單元 32 項、後端單元與隔離 56 項、資料庫 schema 4 項一併通過。另有 247 項未選入及 1 則既有 TestClient 棄用警告。 [整合執行紀錄](../test-runs/local-20261206-233436-99dd2f/09.log) · [測試計畫](JoinPal-TEST-PLAN.md#待補強的後端整合測試)

## 執行指令

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --backend-k 'check_in or share or only_the_author_edits_or_deletes or test_private_review_report'
```

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261206-233436-99dd2f -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "check_in or share or only_the_author_edits_or_deletes or test_private_review_report"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261206-233436-99dd2f -f tests/local-compose.yaml down --volumes`
