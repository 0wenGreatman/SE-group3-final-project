# JoinPal IT-04 主辦功能模組複驗報告

**執行結果 `PASS`。**

- `run_id` `local-20261205-195116-7dd7d8`
- 時間 `2026-12-05 19:51:16 +0800` 至 `2026-12-05 19:51:48 +0800`（Asia/Taipei）
- Git 基線 `a28b6e43e2e84f658837fd012932edd7ef3f0e4c`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫 v1.2 的 IT-04](JoinPal-TEST-PLAN.md#4-integration-testing-整合測試) 及 [§7 重跑與結案](JoinPal-TEST-PLAN.md#7-自動化交接與結案)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Docker context | `PASS` | 結束碼 0 | 0.09 秒 | [執行紀錄](../test-runs/local-20261205-195116-7dd7d8/01.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.64 秒 | [執行紀錄](../test-runs/local-20261205-195116-7dd7d8/02.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.31 秒 | [執行紀錄](../test-runs/local-20261205-195116-7dd7d8/03.log) |
| IT-04 test_hosting module | `PASS` | 14 passed, 1 warning in 16.61s | 18.34 秒 | [執行紀錄](../test-runs/local-20261205-195116-7dd7d8/04.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.92 秒 | [執行紀錄](../test-runs/local-20261205-195116-7dd7d8/05.log) |

## 結果與驗收範圍

- 以全新隔離 MySQL／Mailpit 執行 `test_hosting` 全模組，14 項皆通過。併行案例使用同一活動的主辦與兩位會員，驗證取消成功、報名回應符合案例預期，且取消後資料庫的有效報名數為零。 [既有案例](../../tests/backend/test_hosting.py#L208)
- 本輪未重現並行登入 `503`，MySQL 診斷共捕捉到 0 筆驅動程式錯誤。診斷透過 SQLAlchemy 的 `handle_error` 事件記錄 MySQL 錯誤碼、操作類型、已知資料表及測試名稱供排查。 [診斷摘要](../test-runs/local-20261205-195116-7dd7d8/04.log) · [診斷程式](../test-runs/local-20261205-195116-7dd7d8/joinpal_mysql_diagnostics.py)
- 本次模組複驗為 `PASS`。原完整套件曾在登入階段收到 `503`，該輪仍保留 `FAIL`，原因待確認。 `IT-05` 和 `IT-14` 的寫入失敗與交易回滾仍依各自的計畫判準驗證。 [前次完整整合報告](JoinPal-LOCAL-INTEGRATION-local-20261205-182212-68a451.md) · [IT-05 與 IT-14](JoinPal-TEST-PLAN.md#待補強的後端整合測試)

## 執行指令

pytest 程序的 `PYTHONPATH` 包含本次診斷程式所在目錄 `output/test-runs/local-20261205-195116-7dd7d8`。

- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-195116-7dd7d8 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- IT-04 test_hosting module，工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m pytest -v --tb=short -p joinpal_mysql_diagnostics -o log_cli=true --log-cli-level=WARNING ../../tests/backend/test_hosting.py`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261205-195116-7dd7d8 -f tests/local-compose.yaml down --volumes`
