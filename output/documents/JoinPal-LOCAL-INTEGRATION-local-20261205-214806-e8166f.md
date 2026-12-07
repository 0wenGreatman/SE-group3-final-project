# JoinPal IT-08.01／IT-14.02 人工簽到回滾報告

**執行結果 `PASS`。**

- `run_id` `local-20261205-214806-e8166f`
- 時間 `2026-12-05 21:48:06 +0800` 至 `2026-12-05 21:49:26 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區包含新增的整合測試。
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫 v1.2](JoinPal-TEST-PLAN.md#待補強的後端整合測試) 的 `IT-08`、`IT-14` 與 `UC-05 E7`，涵蓋人工簽到與稽核同交易。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.62 秒 | [執行紀錄](../test-runs/local-20261205-214806-e8166f/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 4.94 秒 | [執行紀錄](../test-runs/local-20261205-214806-e8166f/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.09s | 2.72 秒 | [執行紀錄](../test-runs/local-20261205-214806-e8166f/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.11 秒 | [執行紀錄](../test-runs/local-20261205-214806-e8166f/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.56 秒 | [執行紀錄](../test-runs/local-20261205-214806-e8166f/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 27.074s | 27.34 秒 | [執行紀錄](../test-runs/local-20261205-214806-e8166f/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 12.66 秒 | [執行紀錄](../test-runs/local-20261205-214806-e8166f/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 21 passed, 257 deselected, 1 warning in 24.66s | 26.88 秒 | [執行紀錄](../test-runs/local-20261205-214806-e8166f/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.30 秒 | [執行紀錄](../test-runs/local-20261205-214806-e8166f/10.log) |

## 人工簽到回滾結果

在隔離 MySQL 8.4 建立公開活動及一筆已核准的 `zoro` 報名，將活動移至距開始約 20 分鐘的合法簽到時窗。主辦 `luffy` 透過 `POST /api/registrations/{id}/check-in` 執行人工簽到。暫時 trigger 在 `audit_log` 寫入前檢查同一交易內已有該筆人工簽到，再令稽核寫入回傳 MySQL `1644`。 [測試程式](../../tests/backend/test_registration_write_failures.py#L270) · [診斷與測試結果](../test-runs/local-20261205-214806-e8166f/09.log#L55)

| 階段 | 實際結果 |
| --- | --- |
| 稽核寫入失敗 | API 回 `503`。獨立連線查無簽到與稽核紀錄，原核准報名與已提交的通知保留。 |
| 移除故障後重試 | API 回成功。MySQL 各保留一筆 `MANUAL` 簽到和 `MANUAL_CHECK_IN` 成功稽核。兩者的操作者均為 `luffy`、時間相同，API 的 `checkedAt` 與資料庫時間一致。 |
| 再送人工簽到與參與者自助查驗 | 主辦重送回 `409`。`zoro` 自助簽到回 `ALREADY` 及原 `checkedAt`。獨立連線確認原兩筆紀錄保持一致。 |

本輪後端選取 21 項全數通過，包含 1 個新增案例與 20 個相鄰回歸。MySQL 診斷共捕捉到 8 筆預期的 `1644`，來自 6 項 `IT-05`、既有 `IT-14.01` 和本次案例。其他 257 項後端案例未選入。 [完整選取結果](../test-runs/local-20261205-214806-e8166f/09.log)

## 執行指令

本輪沿用 [MySQL 診斷程式](../test-runs/local-20261205-195116-7dd7d8/joinpal_mysql_diagnostics.py)，將所在目錄加入 `PYTHONPATH`，並設定 `PYTEST_ADDOPTS='-p joinpal_mysql_diagnostics -o log_cli=true --log-cli-level=WARNING'`。

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --backend-k 'test_registration_write_failures or check_in'
```

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-214806-e8166f -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "test_registration_write_failures or check_in"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-214806-e8166f -f tests/local-compose.yaml down --volumes`
