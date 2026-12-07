# JoinPal IT-08 簽到回應遺失初次執行報告

**執行結果 `PASS`。**

- `run_id` `local-20261205-220325-a7d638`
- 時間 `2026-12-05 22:03:25 +0800` 至 `2026-12-05 22:04:52 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.49 秒 | [執行紀錄](../test-runs/local-20261205-220325-a7d638/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 5.12 秒 | [執行紀錄](../test-runs/local-20261205-220325-a7d638/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.47s | 2.75 秒 | [執行紀錄](../test-runs/local-20261205-220325-a7d638/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261205-220325-a7d638/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.64 秒 | [執行紀錄](../test-runs/local-20261205-220325-a7d638/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 25.327s | 25.56 秒 | [執行紀錄](../test-runs/local-20261205-220325-a7d638/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 14.38 秒 | [執行紀錄](../test-runs/local-20261205-220325-a7d638/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 23 passed, 257 deselected, 1 warning in 32.45s | 34.16 秒 | [執行紀錄](../test-runs/local-20261205-220325-a7d638/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.47 秒 | [執行紀錄](../test-runs/local-20261205-220325-a7d638/10.log) |

## IT-08 回應遺失結果

`IT-08.02` 自助簽到及 `IT-08.03` 人工簽到在 FastAPI 完成首次成功回應後，由測試傳輸層丟棄回應。獨立 MySQL 連線在重送之前已查到唯一的簽到紀錄，人工案例也查到一筆對應的成功稽核。自助重送回 `ALREADY` 與原時間，人工重送回 HTTP `409`，重新查詢得到原始簽到結果。兩項新增案例及 21 項相關回歸全數通過。 [後端執行紀錄](../test-runs/local-20261205-220325-a7d638/09.log#L20)

本輪執行使用初版案例。後續將重試時鐘移後一分鐘，以便偵測重送是否覆寫原時間。 [帶時鐘位移的重跑報告](JoinPal-LOCAL-INTEGRATION-local-20261205-220501-486c42.md)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-220325-a7d638 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "test_registration_write_failures or check_in"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-220325-a7d638 -f tests/local-compose.yaml down --volumes`
