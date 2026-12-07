# JoinPal 本機整合測試報告

**執行結果 `FAIL`。**

- `run_id` `local-20261205-182212-68a451`
- 時間 `2026-12-05 18:22:12 +0800` 至 `2026-12-05 18:31:38 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區乾淨
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 2.62 秒 | [執行紀錄](../test-runs/local-20261205-182212-68a451/01.log) |
| 前端 build | `PASS` | 結束碼 0 | 13.28 秒 | [執行紀錄](../test-runs/local-20261205-182212-68a451/02.log) |
| 後端單元與隔離（UT-04） | `PASS` | 56 passed in 4.11s | 9.83 秒 | [執行紀錄](../test-runs/local-20261205-182212-68a451/03.log) |
| Playwright 模擬 API 回歸 | `NOT_RUN` | 使用 --browser 時執行 | — | — |
| Docker context | `PASS` | 結束碼 0 | 0.17 秒 | [執行紀錄](../test-runs/local-20261205-182212-68a451/05.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.91 秒 | [執行紀錄](../test-runs/local-20261205-182212-68a451/06.log) |
| 資料庫 schema（IT-12） | `PASS` | Ran 4 tests in 46.530s | 46.97 秒 | [執行紀錄](../test-runs/local-20261205-182212-68a451/07.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 23.19 秒 | [執行紀錄](../test-runs/local-20261205-182212-68a451/08.log) |
| 後端 MySQL／Mailpit 整合（IT-01～12 既有案例） | `FAIL` | 1 failed, 269 passed, 1 warning in 460.48s (0:07:40) | 465.94 秒 | [執行紀錄](../test-runs/local-20261205-182212-68a451/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 3.14 秒 | [執行紀錄](../test-runs/local-20261205-182212-68a451/10.log) |

## 合併版核對

- `test_service_repository_boundary.py` 的 9 個 Service／Repository 邊界案例全數通過。
- `IT-05` 的兩個既有案例通過。在背景工作結算前，Auto 新報名和 Manual 人工核准均未取得剛到期的保留名額，較早的合格候補取得遞補邀請。 [候補優先案例](../../tests/backend/test_registrations.py#L265)
- 唯一失敗為 `test_concurrent_cancel_and_apply_leave_no_active_registration`。案例的並行登入預期回傳 HTTP `200`，實際收到 `503`，記錄到 SQLAlchemy `OperationalError`。測試在收齊取消與報名回應之前就因登入失敗退出，這輪的競合斷言未完成。 [失敗案例](../../tests/backend/test_hosting.py#L208) · [完整 pytest 日誌](../test-runs/local-20261205-182212-68a451/09.log)
- 使用新的隔離資料庫單獨複驗該案例，結果為 `PASS`。完整套件本次為 `FAIL`，並行登入偶發 `503` 的根因待確認。 [針對性複驗報告](JoinPal-LOCAL-INTEGRATION-local-20261205-183346-76806d.md)
- 後續在啟用 MySQL 錯誤碼診斷的隔離環境重跑 `test_hosting` 全模組，14 項通過，未捕捉到 MySQL 驅動程式錯誤。 [IT-04 模組複驗報告](JoinPal-HOSTING-RECHECK-local-20261205-195116-7dd7d8.md)
- 同一合併版掛載診斷後重跑完整套件，後端整合 270 項全通過，先前的並行登入 `503` 未重現。 [完整診斷複驗報告](JoinPal-LOCAL-INTEGRATION-local-20261205-200046-f47a1a.md)

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- 後端單元與隔離（UT-04），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 資料庫 schema（IT-12），工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests/database/test_constraints.py`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-182212-68a451 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 後端 MySQL／Mailpit 整合（IT-01～12 既有案例），工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short --ignore=../../tests/backend/test_client_ip.py --ignore=../../tests/backend/test_gmail.py`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-182212-68a451 -f tests/local-compose.yaml down --volumes`
