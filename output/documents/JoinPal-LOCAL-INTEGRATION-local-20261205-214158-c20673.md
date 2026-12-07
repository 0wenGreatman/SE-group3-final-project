# JoinPal IT-14.01 釋位與候補保留回滾報告

**執行結果 `PASS`。**

- `run_id` `local-20261205-214158-c20673`
- 時間 `2026-12-05 21:41:58 +0800` 至 `2026-12-05 21:44:07 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區包含新增的整合測試。
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫 v1.2](JoinPal-TEST-PLAN.md#待補強的後端整合測試) 的 `IT-14` 與 §7，對應 `FR-035～037`、`FR-039`、`FR-040` 的釋位與候補保留流程。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.44 秒 | [執行紀錄](../test-runs/local-20261205-214158-c20673/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 8.75 秒 | [執行紀錄](../test-runs/local-20261205-214158-c20673/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.84s | 3.75 秒 | [執行紀錄](../test-runs/local-20261205-214158-c20673/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.11 秒 | [執行紀錄](../test-runs/local-20261205-214158-c20673/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.86 秒 | [執行紀錄](../test-runs/local-20261205-214158-c20673/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 24.662s | 24.94 秒 | [執行紀錄](../test-runs/local-20261205-214158-c20673/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 14.20 秒 | [執行紀錄](../test-runs/local-20261205-214158-c20673/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 35 passed, 242 deselected, 1 warning in 69.72s (0:01:09) | 72.34 秒 | [執行紀錄](../test-runs/local-20261205-214158-c20673/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.99 秒 | [執行紀錄](../test-runs/local-20261205-214158-c20673/10.log) |

## IT-14.01 結果

隔離 MySQL 8.4 中的活動容量為 1，`zoro` 已核准，`nami` 與 `sanji` 依申請時間等候。測試將台北時間固定在活動開始前三天，由 `zoro` 透過正式取消 API 釋位。測試用 trigger 限定同一活動，在取消交易內看到原報名已標記 `SELF_CANCELLED` 後，才讓 `INSERT waitlist_offer` 回傳 MySQL `1644`。 [測試案例](../../tests/backend/test_registration_write_failures.py#L191) · [故障與結果](../test-runs/local-20261205-214158-c20673/09.log#L42)

| 階段 | 預期 | 實際 |
| --- | --- | --- |
| 候補保留寫入失敗 | API 回 `503`。原核准報名、兩筆候補及已提交資料保持原狀。 | 符合。獨立連線確認原名額仍由 `zoro` 占用，候補保留、取消或遞補通知、成功稽核均無新增。 |
| 移除故障後重試同一取消請求 | 原報名成功取消，第一順位收到唯一的有效保留。 | 符合。`nami` 取得一筆未到期保留，`sanji` 繼續候補。兩則取消通知、一則遞補通知及兩筆成功稽核各只寫入一次。 |
| 再送同一取消請求 | 回 `409`，已提交狀態維持一致。 | 符合。獨立連線重查報名、保留、通知與稽核，資料均與成功取消後相同。 |

本輪後端選取 35 項全數通過，包含新增 `IT-14.01` 與 34 項相鄰回歸。MySQL 診斷的 7 筆 `1644` 對應 6 項 `IT-05` 與本項預期故障。另外 242 項後端案例未選入。 [完整選取結果](../test-runs/local-20261205-214158-c20673/09.log)

## 執行指令

本輪沿用 [MySQL 診斷程式](../test-runs/local-20261205-195116-7dd7d8/joinpal_mysql_diagnostics.py)，將所在目錄加入 `PYTHONPATH`，並設定 `PYTEST_ADDOPTS='-p joinpal_mysql_diagnostics -o log_cli=true --log-cli-level=WARNING'`。

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --backend-k 'test_registration_write_failures or test_registrations or test_free_cancel_audit_failure or test_parallel_free_cancellation'
```

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-214158-c20673 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "test_registration_write_failures or test_registrations or test_free_cancel_audit_failure or test_parallel_free_cancellation"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-214158-c20673 -f tests/local-compose.yaml down --volumes`
