# JoinPal IT-05 寫入失敗與交易回滾報告

**執行結果 `PASS`。**

- `run_id` `local-20261205-212726-c4257f`
- 時間 `2026-12-05 21:27:26 +0800` 至 `2026-12-05 21:29:56 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區包含本輪新增測試。
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫 v1.2](JoinPal-TEST-PLAN.md#待補強的後端整合測試) 的 `IT-05`、UC-02 E4／E6 及 §7。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 2.00 秒 | [執行紀錄](../test-runs/local-20261205-212726-c4257f/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 7.45 秒 | [執行紀錄](../test-runs/local-20261205-212726-c4257f/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 3.30s | 5.05 秒 | [執行紀錄](../test-runs/local-20261205-212726-c4257f/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.14 秒 | [執行紀錄](../test-runs/local-20261205-212726-c4257f/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 1.05 秒 | [執行紀錄](../test-runs/local-20261205-212726-c4257f/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 27.560s | 27.92 秒 | [執行紀錄](../test-runs/local-20261205-212726-c4257f/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 18.83 秒 | [執行紀錄](../test-runs/local-20261205-212726-c4257f/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 43 passed, 233 deselected, 1 warning in 82.56s (0:01:22) | 84.97 秒 | [執行紀錄](../test-runs/local-20261205-212726-c4257f/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.31 秒 | [執行紀錄](../test-runs/local-20261205-212726-c4257f/10.log) |

## IT-05 新增案例

在隔離 MySQL 8.4 建立容量 1 的公開活動，主辦為 `luffy`，申請人為 `zoro`。透過正式 FastAPI 報名及人工核准 API，從對應 Repository 寫入點讓請求交易收到 MySQL `1644`。每個案例以獨立連線核對提交前後的報名、審核欄位及站內通知，移除故障後再送出同一請求。 [測試程式](../../tests/backend/test_registration_write_failures.py)

| 案例 | 故障注入點 | 實際結果 |
| --- | --- | --- |
| `IT-05.01` | Auto 報名寫入 | HTTP `503`，無報名或通知。重試後一筆 `APPROVED`，主辦與申請人各收到一則通知。 |
| `IT-05.02` | Auto 第二筆通知寫入 | HTTP `503`，報名與已寫入的第一則通知均回滾。重試後一筆 `APPROVED`，通知各一則。 |
| `IT-05.03` | Manual 報名寫入 | HTTP `503`，無報名或通知。重試後一筆 `PENDING`，保留正式名額，通知各一則。 |
| `IT-05.04` | Manual 第二筆通知寫入 | HTTP `503`，待審報名及第一則通知均回滾。重試後一筆 `PENDING`，通知各一則。 |
| `IT-05.05` | 主辦核准寫入 | HTTP `503`，原 `PENDING`、原報名及審核欄位、既有通知均保留。重試後同一筆報名轉為 `APPROVED`，新增一則核准通知。 |
| `IT-05.06` | 主辦核准後的通知寫入 | HTTP `503`，核准寫入回滾，保留原 `PENDING` 與既有通知。重試後同一筆核准並新增一則通知。 |

後端選取的 43 項全數通過，其中新增 6 項、相鄰回歸 37 項。相鄰案例包含候補到期優先、最後一席併發、人工審核與 Service／Repository 邊界。MySQL 診斷的 6 筆 `1644` 均對應預期注入；其他 233 個後端案例未入選本輪。 [完整選取結果](../test-runs/local-20261205-212726-c4257f/09.log)

## 執行指令

本輪沿用 [MySQL 診斷程式](../test-runs/local-20261205-195116-7dd7d8/joinpal_mysql_diagnostics.py)，將所在目錄加入 `PYTHONPATH`，並設定 `PYTEST_ADDOPTS='-p joinpal_mysql_diagnostics -o log_cli=true --log-cli-level=WARNING'`。

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --backend-k 'test_registration_write_failures or test_registrations or test_service_repository_boundary or test_manual_ownership_privacy_and_notifications or test_concurrent_last_seat_and_duplicate_request'
```

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-212726-c4257f -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "test_registration_write_failures or test_registrations or test_service_repository_boundary or test_manual_ownership_privacy_and_notifications or test_concurrent_last_seat_and_duplicate_request"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-212726-c4257f -f tests/local-compose.yaml down --volumes`
