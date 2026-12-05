# JoinPal IT-08 簽到回應遺失測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261205-220501-486c42`
- 時間 `2026-12-05 22:05:01 +0800` 至 `2026-12-05 22:06:21 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據測試計畫 §4 的 `IT-08` 與 `UC-05 E7`。 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md#待補強的後端整合測試)
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.47 秒 | [執行紀錄](../test-runs/local-20261205-220501-486c42/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 5.77 秒 | [執行紀錄](../test-runs/local-20261205-220501-486c42/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 1.50s | 2.64 秒 | [執行紀錄](../test-runs/local-20261205-220501-486c42/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261205-220501-486c42/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.58 秒 | [執行紀錄](../test-runs/local-20261205-220501-486c42/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 23.153s | 23.42 秒 | [執行紀錄](../test-runs/local-20261205-220501-486c42/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 13.80 秒 | [執行紀錄](../test-runs/local-20261205-220501-486c42/08.log) |
| 後端 MySQL／Mailpit 整合（篩選案例） | `PASS` | 23 passed, 257 deselected, 1 warning in 27.98s | 29.91 秒 | [執行紀錄](../test-runs/local-20261205-220501-486c42/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.33 秒 | [執行紀錄](../test-runs/local-20261205-220501-486c42/10.log) |

## 簽到回應遺失結果

兩個案例分別建立一場公開活動及一筆已核准報名，並在開放時窗透過正式 API 簽到。FastAPI 完成首次 HTTP 200 回應後，測試用 ASGI 包裝層將回應全部丟棄，客戶端收到 `httpx.ReadError`。獨立 MySQL 連線在重送前查到已提交的紀錄。重送時將測試時鐘往後推一分鐘，且仍在合法簽到時窗內。 [測試程式](../../tests/backend/test_check_in_response_loss.py#L46)

| 案例 | 重送前 | 重送及重新查詢 |
| --- | --- | --- |
| `IT-08.02` 自助簽到 | MySQL 恰有一筆 `SELF` 簽到，操作者為會員 `zoro`。 | 重送回 `ALREADY` 與首次 `checkedAt`。`/api/state` 顯示原時間與 `SELF`。 |
| `IT-08.03` 人工簽到 | MySQL 恰有一筆 `MANUAL` 簽到及一筆成功稽核，操作者均為主辦 `luffy`，時間一致。 | 主辦重送回 HTTP `409`，會員自助重送回 `ALREADY` 與首次 `checkedAt`。兩種身分的 `/api/state` 均顯示原時間與 `MANUAL`。 |

兩個案例皆從獨立連線確認重送後簽到 ID、操作者、方式、時間及稽核與首次提交一致。本輪 23 項後端整合案例全數通過，包含 2 項新案例與 21 項相關回歸，另有 257 項未選入及 1 則既有 Starlette TestClient 棄用警告。 [後端執行紀錄](../test-runs/local-20261205-220501-486c42/09.log#L20) · [初次執行報告](JoinPal-LOCAL-INTEGRATION-local-20261205-220325-a7d638.md)

## 執行指令

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --backend-k 'test_registration_write_failures or check_in'
```

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-220501-486c42 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（篩選案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py -k "test_registration_write_failures or check_in"`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-220501-486c42 -f tests/local-compose.yaml down --volumes`
