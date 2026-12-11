# JoinPal SMOKE-LOCAL 人員 B 執行報告

**執行結果 `PASS`。**

- `run_id` `local-20261210-212344-081970`
- 時間 `2026-12-10 21:23:44 +0800` 至 `2026-12-10 21:24:23 +0800`（Asia/Taipei）
- Git 基線 `2a679cf99d06064bafeeb2cb9e46f10fef7de33c`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Docker context | `PASS` | 結束碼 0 | 0.19 秒 | [執行紀錄](../test-runs/local-20261210-212344-081970/01.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 1.02 秒 | [執行紀錄](../test-runs/local-20261210-212344-081970/02.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.77 秒 | [執行紀錄](../test-runs/local-20261210-212344-081970/03.log) |
| 隔離 MySQL 遷移 | `PASS` | 結束碼 0 | 7.70 秒 | [執行紀錄](../test-runs/local-20261210-212344-081970/04.log) |
| 前端 build | `PASS` | 結束碼 0 | 9.70 秒 | [執行紀錄](../test-runs/local-20261210-212344-081970/05.log) |
| SMK-01～03（本機預跑） | `PASS` | ℹ pass 3 | 0.50 秒 | [執行紀錄](../test-runs/local-20261210-212344-081970/06.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.55 秒 | [執行紀錄](../test-runs/local-20261210-212344-081970/07.log) |

## 執行指令

- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261210-212344-081970 -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 隔離 MySQL 遷移，工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m app.cli migrate`
- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- SMK-01～03（本機預跑），工作目錄 `.`，指令 `node --test tests/smoke/deployment.test.mjs`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261210-212344-081970 -f tests/local-compose.yaml down --volumes`

## 驗收依據與取證

- 測試計畫 v1.4（2026-12-09），本機工作區基線。
- 入口 `python tests/run_person_b.py SMOKE-LOCAL --port 15185`。
- 本報告記錄預跑。正式結果依計畫環境及門檻判定。
- 本機 FastAPI `-m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 15185 --no-access-log`，入口 `http://127.0.0.1:15185`。
- [FastAPI 日誌](../test-runs/local-20261210-212344-081970/fastapi.log)
