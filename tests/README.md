# JoinPal 自動化測試

| 位置 | 用途 |
| --- | --- |
| `frontend/` | Node.js 單元測試與 Playwright 設定 |
| `frontend/browser/` | 以模擬 API 執行的 Chromium 回歸測試 |
| `frontend/acceptance/` | 以真實 FastAPI 和 MySQL 執行的瀏覽器驗收 |
| `backend/` | pytest 單元、隔離測試與 MySQL／Mailpit 整合測試 |
| `database/` | 在獨立 MySQL 容器中驗證 schema 與約束 |
| `smoke/` | 獨立驗證部署後的 API／MySQL 健康、前端靜態資源與訪客活動快照。見 [部署冒煙測試](../output/documents/JoinPal-TEST-PLAN.md#6-smoke-testing-部署冒煙測試)。 |
| `system/` | 以實際 HTTP 和隔離 MySQL 驗證 ST-01 併發報名，以及 ST-04 的取消、遞補、截止與容量競合。 |

## 本機整合測試與報告

先啟動 Docker Desktop，在 `code/frontend` 用 `npm.cmd ci` 安裝依賴，並在 `code/backend/.venv` 的 Python 3.11 環境安裝 `code/backend/requirements.lock.txt`。從 repo 根目錄執行：

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py
```

入口會執行前端單元、build、後端隔離、獨立 schema 和後端整合測試。加 `--browser` 可同時跑 Playwright 模擬 API 回歸，先在 `code/frontend` 執行 `npx.cmd playwright install chromium`。

重跑特定後端整合案例可加 `--backend-k "案例名稱或 pytest -k 運算式"`，報告會標示該次使用篩選條件。

整合測試會建立本次專用的 Compose 專案，使用 `127.0.0.1:13307`、`11025`、`18025` 供 MySQL、SMTP、Mailpit HTTP 使用。執行前請讓這三個埠保持空閒。runner 會產生臨時 MySQL 密碼、注入測試環境設定，並在結束時移除該 Compose 專案。第一次執行時 Docker 會下載所需映像。

每次透過 runner 執行都會新增一份 [測試報告](../output/documents/)，並在 `output/test-runs/<run_id>/` 留下本機執行紀錄。失敗、阻塞或中斷的執行也會寫報告。

## 瀏覽器回歸與真實堆疊驗收

在 `code/frontend` 安裝 Chromium headless shell 後，從 repo 根目錄執行需要的套件。每次執行各自產出一份報告。

```powershell
# 在 code/frontend 安裝
npx.cmd playwright install chromium --only-shell

# 回到 repo 根目錄後，先選擇要跑的套件
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --browser-only
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-02
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-03
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-04
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-05
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-06
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-07
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-08
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-09
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-10
```

`--browser-only` 跑既有的模擬 API 回歸。`--acceptance` 預設執行 `AT-01`，也可指定其他案例 ID。runner 將前端 build 與 FastAPI 同源部署在 `127.0.0.1:5185`，建置並清理本輪專用 MySQL／Mailpit。AT-01 與 AT-02 的主辦使用示範帳號在 UI 建立與發布待驗收活動。Playwright trace 存於 `output/test-runs/<run_id>/playwright/`。

如果 Windows 保留了預設的驗收埠，可附加 `--acceptance-port 15185` 指定空閒的 loopback 埠。

`AT-05` 從隔離的 Mailpit 取得驗證與重設信件，產出帳號流程截圖與測試報告。

`AT-07` 使用獨立瀏覽器工作階段驗收收藏撤權、公告收件與通知已讀。公開活動建立五種報名狀態，指定名單活動驗證僅受邀者。測試資料程式只在本輪隔離 MySQL 補入兩個已驗證的測試帳號。

`AT-08` 以獨立會員及 Admin 工作階段驗收檢舉、結案、刪文、下架、停用選項和會員更正，包含下架後原參與者唯讀查閱已核准報名的 `AT-08-01`。測試資料程式在本輪隔離 MySQL 指定示範 Admin，並為評論案例準備已結束且已簽到的活動。

`AT-09` 以獨立角色工作階段驗收下架後停權、恢復、提名回覆與獨立移轉。`AT-10` 驗收原主辦直接復開、移轉後獨立復開，以及原截止、提前截止、到期候補、復開判定、主辦資格和原訂結束時間邊界。

## 人員 B 的本機冒煙與併發測試

從 repo 根目錄執行。沿用本機隔離 Compose，請保留測試資料服務的三個埠與 FastAPI 的 `15185`。可用 `--port` 改用另一個 loopback 埠。

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_person_b.py SMOKE-LOCAL
.\code\backend\.venv\Scripts\python.exe tests\run_person_b.py ST-01 --pilot
.\code\backend\.venv\Scripts\python.exe tests\run_person_b.py ST-01
.\code\backend\.venv\Scripts\python.exe tests\run_person_b.py ST-04 --pilot
.\code\backend\.venv\Scripts\python.exe tests\run_person_b.py ST-04
```

冒煙預跑先建置前端，再跑原有的 Node.js 冒煙測試。ST-01 預跑用 20 人搶 5 席，完整輪次用 1,000 人搶 100 席。會員與工作階段使用虛構資料及正式的工作階段建立邏輯準備。所有申請用同一排定起點，報告保留實際送出時點、收到首筆回應前已送出的數量、HTTP 與 MySQL 對帳。候補先依報名時間排列，同時間依計畫只檢查名次連續與唯一。報告在 `output/documents/`，去敏逐筆樣本及資料對帳在 `output/test-runs/<run_id>/`。正式部署冒煙仍須在已確認的隔離 HTTPS 修訂版執行。

ST-04 的 runner 只在本機隔離堆疊為 FastAPI 與其背景 worker 控制台北時鐘，檢查截止前一秒、恰到及後一秒。同步輪次先鎖該活動的 MySQL 資料列，讓請求重疊後放行。每種競合使用新活動，執行紀錄保存送達時間、HTTP 結果、MySQL 死鎖計數，以及報名、遞補、取消、通知和稽核對帳。

## 逐套執行

| 工作目錄 | 指令 |
| --- | --- |
| `code/frontend` | `npm.cmd test`、`npm.cmd run build`、`npm.cmd run test:browser` |
| `code/backend` | `./.venv/Scripts/python.exe -m pytest -q ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py` |
| `code/backend` | `./.venv/Scripts/python.exe -m pytest -q`。需本機 MySQL、Mailpit 及開發設定。 |
| repo 根目錄 | `./code/backend/.venv/Scripts/python.exe -m pytest -q tests/backend/test_client_ip.py tests/backend/test_gmail.py` |
| repo 根目錄 | `python tests/database/test_constraints.py` |
