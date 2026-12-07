# JoinPal 本機整合測試報告

**執行結果 `PASS`。**

- `run_id` `local-20261205-200046-f47a1a`
- 時間 `2026-12-05 20:00:46 +0800` 至 `2026-12-05 20:04:38 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫 v1.2](JoinPal-TEST-PLAN.md) §4 與 §7。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 1.19 秒 | [執行紀錄](../test-runs/local-20261205-200046-f47a1a/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 6.11 秒 | [執行紀錄](../test-runs/local-20261205-200046-f47a1a/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 3.17s | 4.34 秒 | [執行紀錄](../test-runs/local-20261205-200046-f47a1a/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261205-200046-f47a1a/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.61 秒 | [執行紀錄](../test-runs/local-20261205-200046-f47a1a/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 22.426s | 22.67 秒 | [執行紀錄](../test-runs/local-20261205-200046-f47a1a/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.34 秒 | [執行紀錄](../test-runs/local-20261205-200046-f47a1a/08.log) |
| 後端 MySQL／Mailpit 整合（IT-01～12 既有案例） | `PASS` | 270 passed, 1 warning in 181.91s (0:03:01) | 184.56 秒 | [執行紀錄](../test-runs/local-20261205-200046-f47a1a/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.16 秒 | [執行紀錄](../test-runs/local-20261205-200046-f47a1a/10.log) |

## 完整複驗與 MySQL 診斷

本輪完整本機套件共 **362 項通過、0 項失敗**，前端 build 通過。前次失敗的 `test_concurrent_cancel_and_apply_leave_no_active_registration` 在完整套件中通過，相關案例未出現並行登入 `503` 或 MySQL 驅動錯誤。前次完整執行的 `FAIL` 紀錄仍保留，該次 `503` 的原因待確認。 [前次完整整合報告](JoinPal-LOCAL-INTEGRATION-local-20261205-182212-68a451.md) · [本輪完整 pytest 日誌](../test-runs/local-20261205-200046-f47a1a/09.log)

隔離測試記錄到 0 筆 MySQL 驅動錯誤。完整後端整合記錄到下列 4 筆，相關案例均通過。

| MySQL 錯誤碼 | 次數 | 出現位置 |
| --- | ---: | --- |
| `1049`，資料庫不存在 | 1 | 登出資料庫錯誤處理案例的 teardown 階段。 |
| `1213`，交易死鎖 | 2 | 跨管理員停權與邀請預覽、停權競合案例，各在 `SELECT user` 發生一次。 |
| `1062`，唯一鍵衝突 | 1 | 兩人搶同一 Email 的驗證案例，在 `UPDATE user` 發生。該案例驗證一方成功、另一方收到 `409`。 |

這四筆診斷分別對應其他案例的執行階段，前次並行登入 `503` 仍需以該請求的 MySQL 診斷判定原因。`IT-05` 既有的到期保留與候補優先 Auto／Manual 案例本輪均通過。 [IT-05 測試判準](JoinPal-TEST-PLAN.md#待補強的後端整合測試)

## 執行指令

重用前次模組複驗的 [MySQL 診斷程式](../test-runs/local-20261205-195116-7dd7d8/joinpal_mysql_diagnostics.py)，加入 pytest 的 `PYTHONPATH` 和 `PYTEST_ADDOPTS`。從 repo 根目錄執行下列入口可重現本輪設定。

```powershell
$diagnosticPath = (Resolve-Path 'output/test-runs/local-20261205-195116-7dd7d8').Path
$env:PYTHONPATH = $diagnosticPath
$env:PYTEST_ADDOPTS = '-p joinpal_mysql_diagnostics -o log_cli=true --log-cli-level=WARNING'
.\code\backend\.venv\Scripts\python.exe tests\run_local.py
```

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-200046-f47a1a -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（IT-01～12 既有案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-200046-f47a1a -f tests/local-compose.yaml down --volumes`
