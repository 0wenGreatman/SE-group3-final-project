# JoinPal SYS-02 Windows 瀏覽器矩陣（測試計畫 v1.4）

**執行結果 `BLOCKED`。**

- `run_id` `local-20261212-134433-bb60da`
- 時間 `2026-12-12 13:44:33 +0800` 至 `2026-12-12 13:57:24 +0800`（Asia/Taipei）
- Git 基線 `b023d4af66afa147587c2d4071ce590cd1ffbf17`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v22.21.1、Python 3.12.10
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端 build | `PASS` | 結束碼 0 | 5.89 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/01.log) |
| Docker context | `PASS` | 結束碼 0 | 0.08 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/02.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.89 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/03.log) |
| chrome 實際版本 | `PASS` | 結束碼 0 | 2.03 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/04.log) |
| chrome 瀏覽器 | `PASS` | 158.0.8127.108 | — | — |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 17.50 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/06.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.84 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/07.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 2.64 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/08.log) |
| chrome AT-01 第 1 輪 公開招募與報名 | `PASS` | 1 passed (26.7s) | 28.78 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/09.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.25 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/10.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.62 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/11.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.55 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/12.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 2.08 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/13.log) |
| chrome AT-01 第 2 輪 公開招募與報名 | `PASS` | 1 passed (28.4s) | 30.17 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/14.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.06 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/15.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 13.75 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/16.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.20 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/17.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 3.14 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/18.log) |
| chrome AT-01 第 3 輪 公開招募與報名 | `PASS` | 1 passed (29.4s) | 31.77 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/19.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.19 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/20.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.61 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/21.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.06 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/22.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 2.00 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/23.log) |
| chrome AT-02 第 1 輪 受限活動存取 | `PASS` | 2 passed (30.9s) | 32.44 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/24.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.78 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/25.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.47 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/26.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.02 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/27.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 1.97 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/28.log) |
| chrome AT-02 第 2 輪 受限活動存取 | `PASS` | 2 passed (37.9s) | 39.81 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/29.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.66 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/30.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.52 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/31.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.06 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/32.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 2.33 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/33.log) |
| chrome AT-02 第 3 輪 受限活動存取 | `PASS` | 2 passed (40.9s) | 42.48 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/34.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.34 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/35.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 17.05 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/36.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 3.02 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/37.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 3.16 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/38.log) |
| chrome AT-03 第 1 輪 時間調查轉活動草稿 | `PASS` | 1 passed (34.5s) | 36.39 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/39.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.73 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/40.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 13.89 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/41.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.39 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/42.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 2.25 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/43.log) |
| chrome AT-03 第 2 輪 時間調查轉活動草稿 | `PASS` | 1 passed (25.3s) | 27.02 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/44.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.34 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/45.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 13.84 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/46.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.39 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/47.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 2.50 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/48.log) |
| chrome AT-03 第 3 輪 時間調查轉活動草稿 | `PASS` | 1 passed (37.2s) | 39.28 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/49.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.91 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/50.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 10.80 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/51.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.75 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/52.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 2.80 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/53.log) |
| chrome AT-04 第 1 輪 簽到與活動後分享 | `PASS` | 3 passed (58.6s) | 60.59 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/54.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.98 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/55.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 13.94 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/56.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.09 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/57.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 2.38 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/58.log) |
| chrome AT-04 第 2 輪 簽到與活動後分享 | `PASS` | 3 passed (59.9s) | 62.09 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/59.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 1.92 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/60.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 13.86 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/61.log) |
| 遷移驗收資料庫 | `PASS` | 結束碼 0 | 2.39 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/62.log) |
| 載入驗收用示範帳號和活動 | `PASS` | 結束碼 0 | 2.25 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/63.log) |
| chrome AT-04 第 3 輪 簽到與活動後分享 | `PASS` | 3 passed (1.0m) | 65.12 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/64.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.20 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/65.log) |
| msedge 實際版本 | `BLOCKED` | 結束碼 1 | 0.66 秒 | [執行紀錄](../test-runs/local-20261212-134433-bb60da/66.log) |
| msedge AT-01 第 1 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-01 第 2 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-01 第 3 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-02 第 1 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-02 第 2 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-02 第 3 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-03 第 1 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-03 第 2 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-03 第 3 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-04 第 1 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-04 第 2 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |
| msedge AT-04 第 3 輪 | `BLOCKED` | 瀏覽器通道無法啟動 | — | — |

[Playwright trace 與附件](../test-runs/local-20261212-134433-bb60da/playwright/)

## 執行指令

- 前端 build，工作目錄 `code\frontend`，指令 `npm.cmd run build`
- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- chrome 實際版本，工作目錄 `.`，指令 `node --input-type=module -e "import { chromium } from \"./tests/frontend/playwright.js\";const browser = await chromium.launch({ channel: process.argv[1], headless: true });try { console.log(browser.version()); } finally { await browser.close(); }" chrome`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-01 第 1 輪 公開招募與報名，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-01[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-01 第 2 輪 公開招募與報名，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-01[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-01 第 3 輪 公開招募與報名，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-01[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-02 第 1 輪 受限活動存取，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-02[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-02 第 2 輪 受限活動存取，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-02[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-02 第 3 輪 受限活動存取，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-02[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-03 第 1 輪 時間調查轉活動草稿，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-03[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-03 第 2 輪 時間調查轉活動草稿，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-03[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-03 第 3 輪 時間調查轉活動草稿，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-03[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-04 第 1 輪 簽到與活動後分享，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-04[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-04 第 2 輪 簽到與活動後分享，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-04[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 遷移驗收資料庫，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli migrate`
- 載入驗收用示範帳號和活動，工作目錄 `code\backend`，指令 `../../.venv/Scripts/python.exe -m app.cli seed`
- chrome AT-04 第 3 輪 簽到與活動後分享，工作目錄 `code\frontend`，指令 `npm.cmd run test:acceptance -- at-04[.]spec[.]js$`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261212-134433-bb60da -f tests/local-compose.yaml down --volumes`
- msedge 實際版本，工作目錄 `.`，指令 `node --input-type=module -e "import { chromium } from \"./tests/frontend/playwright.js\";const browser = await chromium.launch({ channel: process.argv[1], headless: true });try { console.log(browser.version()); } finally { await browser.close(); }" msedge`
