# JoinPal 自動化測試

| 位置 | 用途 |
| --- | --- |
| `frontend/` | Node.js 單元測試與 Playwright 設定 |
| `frontend/browser/` | 以模擬 API 執行的 Chromium 回歸測試 |
| `frontend/acceptance/` | 以真實 FastAPI 和 MySQL 執行的瀏覽器驗收 |
| `backend/` | pytest 單元、隔離測試與 MySQL／Mailpit 整合測試 |
| `database/` | 在獨立 MySQL 容器中驗證 schema 與約束 |
| `smoke/` | 獨立驗證部署後的 API／MySQL 健康、前端靜態資源與訪客活動快照。見 [部署冒煙測試](../output/documents/JoinPal-TEST-PLAN.md#6-smoke-testing-部署冒煙測試)。 |
| `system/` | 以實際 HTTP 和隔離 MySQL 驗證 ST-01 併發報名、ST-04 交易競合、ST-05／06 混合負載與卸載恢復，以及 PF-01 查詢與發布負載。 |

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

## 人員 A 期末驗收

從 repo 根目錄執行。SYS-02 使用 Windows 實際安裝的 Chrome 和 Edge。每種瀏覽器依序執行 AT-01～04，每條流程三輪，每輪重建 Compose 測試資料。原結果、去敏 trace 和重跑可用各自的 `run_id` 查閱。

```powershell
python tests/run_local.py --acceptance AT-04
python tests/run_local.py --sys-02-desktop
python tests/run_local.py --sys-02-desktop --sys-02-channel msedge
python tests/run_person_a.py SYS-03
python tests/run_person_a.py ST-02
python tests/run_person_a.py ST-03
python tests/run_person_a.py PF-02-PILOT
```

人員 A 的系統與競合 runner 使用 MySQL `13308`、SMTP `11026`、Mailpit `18026` 與 FastAPI `15186`，同一組埠一次執行一個案例。SYS-03 分開暫停 MySQL 與 Mailpit，並保留交易回滾、回應遺失、背景作業及 Outbox 的結果。ST-02／03 利用隔離 MySQL 的目標資料列同步放行，保留實際送出、重疊請求及獨立連線對帳。

PF-02 本機預跑產生一筆人工核准與一筆候補遞補，計時起點為操作者送出請求，終點為 Playwright 觀測到通知出現在可見 DOM。一般版輸入由 PF-01 同一輪的資料準備流程透過標準輸入傳給 `node tests/frontend/pf-02.mjs output/test-runs/<run_id>`。提供 JSON 的 `origin`、`runId`、`revision`、`clock`、`windowStart`、`windowEnd` 和 `events`。起迄時間使用含時區的 ISO 8601，間隔 300 秒。各事件包含 `action`（`approval` 或 `offer`）、`eventId`、`title`、`registrationId`、`recipientId`、`recipientSession` 和 `hostSession`。每種動作各 30 筆，收件者、活動辨識標題及報名 ID 要可逐筆分辨。私有 Cloud Run 的 IAM 權杖由 `JOINPAL_PF02_ID_TOKEN` 注入。同一輪保留兩份報告與共用時間區間，程式輸出逐筆去敏時間、HTTP 結果及代表性畫面。測試工作階段憑證只經標準輸入送入程式。

### 隔離 GCP 與 SYS-04

期末驗收服務 `joinpal-final-qa` 位於 `project-663e79c1-6672-4984-baf / asia-east1`，使用獨立的 `joinpal-final-qa-db / joinpal_qa`、Secret Manager 資料庫 URL 與只能連到該執行個體的 runtime 身分。Cloud Run 採 IAM 驗證。Mailpit 在同一 Cloud Run instance 的 sidecar 接收測試郵件。資料庫每日備份排程為台北時間 04:00，設定保留 14 份。Cloud Run 最多 2 個 instances，資料庫採與公開站相同的 MySQL 8.0、單區 db-f1-micro，使用獨立 10 GiB SSD。正式效能以該輪實測結果為準。

```powershell
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage CreateSql
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage PrepareRuntime
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage Deploy
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage Smoke

# 使用與應用相同的虛擬環境並安裝雲端 SQL 連線器。
python -m pip install "cloud-sql-python-connector[pymysql]"
python tests/system/st_cloud.py ST-01
python tests/system/st_cloud.py ST-02
python tests/system/st_cloud.py ST-03
python tests/system/st_cloud.py PF-02-PILOT
python tests/system/st_cloud.py ST-04
```

ST-01 雲端千人輪次使用預先建立的 HTTP/2 連線。請先在驗收虛擬環境安裝 `httpx[http2]`。通過輪次的修訂版每容器併發上限是 512。

```powershell
$pfRun = "pfc"  # 各輪改用從未寫入測試資料的唯一後綴
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage Deploy -PerformanceRun $pfRun
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage Smoke -PerformanceRun $pfRun
python tests/system/pf_joint.py --performance-run $pfRun
python tests/run_person_a.py PF-01-02

# ST-05／06 正式雲端輪次沿用人員 B 的 Locust 測試
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage Deploy -PerformanceRun st100a
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage Smoke -PerformanceRun st100a
python tests/system/st56.py --cloud-run st100a --users 100 --round 1
python tests/system/gcp_metrics.py <run_id> --service joinpal-final-qa-pf-st100a

# 一次性建立 SYS-04 的專用還原目的地與 runtime。
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage CreateSql -RestoreTarget
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage PrepareRuntime -RestoreTarget
python tests/system/sys04_cloud.py
```

SYS-04 的 runner 會以隨選備份覆寫已標記的專用 `joinpal-final-qa-restore-db`。測試資料都帶演練的 `run_id`，報告記錄備份前後差異、還原後 SQL 與登入／查詢／報名的 HTTP 結果。RPO 採備份開始時點的保守上界，RTO 從啟動還原算到功能恢復。展示時程確認後另做展示前備份，並確認第一份成功的自動備份。備份還原與 PF／ST 正式負載應排不同時段。

雲端 Locust 輪次使用 Locust 2.43.3 和 Google 簽署的 Cloud SQL Auth Proxy 2.28.2。將驗證簽章後的 Windows x64 執行檔存為 `output/test-runs/tools/cloud-sql-proxy-2.28.2.exe`。腳本會啟動僅監聽 loopback 的程序，結束時關閉。每個正式輪次準備新的驗收資料庫及 `-PerformanceRun` 後綴，保留上一輪資料與證據。伺服器端連線池等待未由該雲端映像匯出，Cloud SQL 執行緒／鎖等待和 Cloud Monitoring 另存。 [Cloud SQL Auth Proxy](https://docs.cloud.google.com/sql/docs/mysql/connect-auth-proxy)

### PF-01／02 隔離站擴容對照

先編譯獨立的 Go 發送器，再以 loopback 合成回應確認固定發送節奏。正式輪次保留既有的 60 個真實 Chrome 工作階段、1,000 位測試會員、200 筆活動、60 秒升載、300 秒維持、50 筆發布和 60 筆通知。每輪使用新後綴，僅改 Cloud Run 最大執行個體數。

```powershell
go build -trimpath -o output/test-runs/tools/pf-arrival.exe tests/system/pf_arrival.go
python tests/system/pf_arrival.py --calibrate output/test-runs/pf-arrival-calibration-new

$pfRun = "scale2"  # 用過後改為全新的後綴，另一輪改為 4
$maxInstances = 2
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage Deploy -PerformanceRun $pfRun -PerformanceMaxInstances $maxInstances
pwsh -NoProfile -File deploy/gcp/setup-acceptance.ps1 -Stage Smoke -PerformanceRun $pfRun -PerformanceMaxInstances $maxInstances
python tests/system/pf_joint.py --performance-run $pfRun --arrival-driver output/test-runs/tools/pf-arrival.exe --require-all-ready
```

兩輪序列執行。發送器的 `arrival-http.jsonl` 記錄排定時點、客戶端確認寫出請求的時點、HTTP 狀態及業務斷言。登入及 IAM 權杖經標準輸入送入執行程序。Cloud Run 請求記錄用本輪識別碼過濾，通知瀏覽器的背景流量另有自己的取樣。待 Cloud Logging 收到記錄後，以 `python tests/system/pf_ingress.py <run_id> --service joinpal-final-qa-pf-scale2` 擷取此次對照的服務端資料，再用 `gcp_metrics.py` 留存執行個體數與資源曲線。若改用新後綴，記錄腳本會依驗收服務名稱檢核範圍。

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

`--workers N` 讓本機 FastAPI 以 N 個 Uvicorn 程序執行，預設 1。一個 Python 程序只用得到一顆 CPU，PR #79 以 4 個程序驗證每秒約 200 次查詢的 PF-01 負載；ST-05 的 FastAPI 容器固定 1 個程序。結束時連同所有 worker 一起停止，supervisor 提前退出也一樣（Windows 以 Job Object 追蹤整個程序樹）。每輪產生一個識別碼，本機 FastAPI 只在 `/api/health` 的回應標頭帶回，健康回應帶著本輪識別碼才算就緒；Windows 另確認測試埠上沒有本輪以外的程序同時監聽。啟動前測試埠已有程序監聽、健康檢查由其他服務回應，或結束後仍有程序監聽，報告都標為 BLOCKED。`/api/state` 的 `Server-Timing` 回應標頭依序記錄 `pool`、`sweep`、`sql`、`build`、`json` 各段毫秒數，可隨樣本一起收集。

## PF-01 本機預跑

PF-01 沿用隔離 Compose，使用 `psutil` 記錄每個 FastAPI worker 和負載產生器的 CPU／記憶體。依 PR #79 的交接，完整本機輪次用四個 worker。從 repo 根目錄準備及執行。

```powershell
.\code\backend\.venv\Scripts\python.exe -m pip install --target output/test-runs/.person-b-deps psutil==7.2.2
.\code\backend\.venv\Scripts\python.exe -m pip install --target output/test-runs/.pf01-deps aiohttp==3.13.3
.\code\backend\.venv\Scripts\python.exe tests\run_person_b.py PF-01 --pilot
.\code\backend\.venv\Scripts\python.exe tests\run_person_b.py PF-01 --workers 4
```

短輪次用 200 筆活動、20 個會員、5 秒升載、15 秒維持及 2 筆發布驗證取樣。完整本機輪次用 200 筆活動、1,000 個會員、60 秒升載、300 秒維持及 5 波共 50 筆發布。每 5 秒排定一次查詢，40%／30%／30% 分別核對列表、搜尋與詳情，三者共用 `/api/state`。維持區間依實際送出時點統計。產生器驗證容許全區間查詢量及跨界／漏送各偏離 1%，每個 5 秒區間偏離 5%（短輪次最少容差 2 筆），並要求全部預定身分實際送出。每波發布在排定時點後 1 秒內送出。

執行報告連到逐筆去敏 HTTP、排程與時鐘、逐秒發送量、主機／App／Docker MySQL 資源、DB 連線與鎖等待、App 連線池及 MySQL 發布對帳。延遲門檻以排定筆數為分母，成功樣本須在維持區間送出，且每個身分至少要取得一次有效快照。查詢錯誤率分別以 HTTP 實際送出筆數及所有查詢嘗試為分母，後者包含送出前的連線失敗。每筆請求分別有 10 秒建立連線與 10 秒接收回應的上限。

Windows 多程序的完整輪次最多使用 384 個負載器連線，為各 worker 的 `select()` socket 上限預留空間。若連線排隊使負載器送不出目標節奏，該輪回報 `BLOCKED`。實際限制記錄於 `schedule.json`。 [Python 平台說明](https://docs.python.org/3.11/library/asyncio-platforms.html#windows)

資源、MySQL、容器、健康探測及每個 worker 的連線池都須在升載和維持區間有樣本，間隔上限為 15 秒。各 worker 分別寫入 `pool-<pid>.jsonl`，`resources.jsonl` 保留每個 worker 的資源用量及加總。健康探測逾時也會留下樣本。種子、發送節奏或監控不足時記為 `BLOCKED`，完整量測未達門檻時記為 `FAIL`。連線池取得時間含可能的連線建立及 pre-ping。

## ST-05／06 本機階梯與恢復

從 repo 根目錄建立與目前 commit 對應的部署映像。既有本機 runner 會使用專用 Docker 網路、MySQL／Mailpit、資料與帳號。Locust、FastAPI、MySQL 與停載探測的紀錄以同一個 run ID 串接。

```powershell
$st56Commit = (git rev-parse --short=12 HEAD).Trim()
$st56Package = node deploy/app/package.mjs
$st56Context = $st56Package -replace '^.*allowlisted files: ', ''
docker build --tag "joinpal-local-st56:$st56Commit" $st56Context

.\code\backend\.venv\Scripts\python.exe -m pip install --target output/test-runs/.person-b-deps locust==2.43.3 psutil==7.2.2
.\code\backend\.venv\Scripts\python.exe tests\run_person_b.py ST-05 --pilot
.\code\backend\.venv\Scripts\python.exe tests\run_person_b.py ST-05 --users 100 --round 1
```

短輪次固定 10 人，依序覆蓋每種任務後使用正式權重。各正式輪次維持參與者／主辦 80%／20%，以 30 秒暖機、60 秒升載與 300 秒維持取證。正式階級依序為 100、200、300、400、500、1,000 人。每階三輪，任一有效輪未達門檻時保留結果並停止升階。各輪停載後立即啟動 ST-06，正式探測每 30 秒一次，5 分鐘內須有連續兩次成功並完成寫入、通知對帳。ST-06 結案另需用乾淨資料複跑 PF-01／02。

報告連到 Locust 統計與完整歷史 CSV、HTTP 逐筆樣本、每輪使用者數、資源與 App 連線池、探測及 MySQL 對帳。HTTP 樣本的送出時點取自 Locust 將操作交給 HTTP client 的時間，連線失敗也計入。六類延遲取自 HTTP 樣本，關鍵寫入另做獨立資料庫對帳。

本機出現連線錯誤或延遲超標時，可加 `--diagnose` 另跑診斷輪。用 `request_id` 將 `http.jsonl` 的送出時間及 socket 錯誤碼與 `app-http.jsonl` 的接收時間、連線池取得、SQL 執行、`sweep()`、快照讀取與回應時間對齊。樣本僅保留錯誤類別、數值與時間，診斷輪保留原門檻並與正式階級輪次分開記錄。

`/api/state` 的 `snapshot_queries` 另記錄程式呼叫位置、SQL 指紋、執行秒數與列數，不含 SQL 原文或參數。`connection_holds` 由 SQLAlchemy checkout／checkin 計時，分開標記 `sweep` 和快照階段。連線取得時間原值仍含排隊、連線建立或 pre-ping 等成本。

診斷模式另以同一個 `request_id` 串接 `http.jsonl` 的健康監控樣本與 `app-health.jsonl`，逐步記錄 App 接收、連線取得、`SELECT 1` 和回應。App 每完成一步就寫入紀錄，便於判讀客戶端逾時後仍在處理的請求。

若要比對閒置連線關閉的影響，可在相同診斷指令加 `--diagnose-keep-alive 15`，只覆寫本輪本機 FastAPI 的 Uvicorn 閒置秒數。負載請求的單筆觀測上限為 10 秒，健康監控探針為 3 秒。

## SYS-01 雲端部署驗收

在 `code/frontend` 執行 `npm.cmd ci` 與 `npx.cmd playwright install chromium`，再從 repo 根目錄執行。完整模式需要互動式終端機、可開啟瀏覽器的桌面、PowerShell 7、已登入的 Google Cloud CLI、測試站的 Cloud Run 服務網址，以及兩個尚未註冊且可收信的測試地址（可用同一個 Gmail 的兩個別名）。程式會建立兩個帳號與一筆標記為 SYS-01 的公開活動，並寄送驗收信件。

```powershell
$sys01Url = 'https://YOUR-JOINPAL-TEST-HOST'
$sys01Project = 'YOUR-GCP-PROJECT'
$sys01Region = 'asia-east1'
$sys01Service = 'YOUR-CLOUD-RUN-SERVICE'

# 用 GET 檢查 HTTPS 同源、健康端點及開發工具設定
node tests/frontend/sys-01.mjs --url $sys01Url

# 將兩個地址改成自己可收件的測試地址
node tests/frontend/sys-01.mjs --url $sys01Url --run --host-email 'YOUR-HOST-TEST-ADDRESS' --member-email 'YOUR-MEMBER-TEST-ADDRESS' `
  --project $sys01Project --region $sys01Region --service $sys01Service
```

GET 模式不建立 SYS-01 測試資料。`/api/state` 含站台例行的到期狀態更新。

1. 看到程式提示後，從 Gmail 開兩封註冊驗證信，確認網址、驗證成功，以及在有效期內重開同一連結會被拒絕。程式會核對兩個帳號的驗證狀態和登入 Cookie。
2. 程式會透過 API 建立活動、送出報名及核准，並讓 Playwright 在通知頁等待「報名已核准」自動出現。
3. 停在重啟提示時，由部署人員在另一個終端機以同一映像與執行設定建立新修訂版。確認新修訂健康後切換流量，再回原終端機輸入 `YES`。程式會用 Cloud Run 資料核對映像 digest、執行設定及承接 100% 流量的修訂版，並重新登入比對帳號、活動、核准報名與通知。
4. 從 Gmail 開 Host 的密碼重設信並設定新密碼。在有效期內重開原連結，提交另一個符合長度規則的新密碼，確認畫面顯示連結無效、已使用或已過期。最後在程式開啟的 Playwright 登入視窗，用第一次成功設定的新密碼登入。密碼只需輸入網頁。程式會核對新登入的帳號，並檢查原密碼已遭拒。

### 重啟測試站

部署人員在第二個 PowerShell 終端機設定同一組 `$sys01Project`、`$sys01Region`、`$sys01Service` 和 `$sys01Url`，先建立新修訂。若服務在測試中收到其他部署，請中止本次驗收。

```powershell
$sys01Cloud = @('--project', $sys01Project, '--region', $sys01Region)
$sys01Before = .\tests\frontend\sys-01-revision.ps1 -Project $sys01Project -Region $sys01Region -Service $sys01Service -SiteUrl $sys01Url | ConvertFrom-Json
$sys01Image = gcloud run revisions describe $sys01Before.revision @sys01Cloud '--format=value(spec.containers[0].image)'
$sys01Tag = 'sys01-' + (Get-Date -Format 'MMddHHmmss')
$sys01New = "$sys01Service-$sys01Tag"
gcloud run deploy $sys01Service @sys01Cloud --image $sys01Image --revision-suffix $sys01Tag --no-traffic --tag $sys01Tag
```

在部署輸出中找到該標籤的 URL。加上 `/api/health` 應回 HTTP 200 並回報 MySQL。確認原修訂仍承接 100% 流量後，再執行切換並移除臨時標籤。

```powershell
gcloud run services update-traffic $sys01Service @sys01Cloud --to-revisions "$sys01New=100" --remove-tags $sys01Tag
```

程式會輸出各步驟結果與測試資料 ID。記錄 Cloud Run 修訂版和 commit 來源。若中途停止，請以全新的受控地址重跑。站台管理者可按終端機的測試帳號標記和活動 ID 處理本次測試資料。 [2026-12-08 SYS-01 報告](../output/documents/JoinPal-SYS-01-cloud-20261208.md)

## 逐套執行

| 工作目錄 | 指令 |
| --- | --- |
| `code/frontend` | `npm.cmd test`、`npm.cmd run build`、`npm.cmd run test:browser` |
| `code/backend` | `./.venv/Scripts/python.exe -m pytest -q ../../tests/backend/test_client_ip.py ../../tests/backend/test_gmail.py` |
| `code/backend` | `./.venv/Scripts/python.exe -m pytest -q`。需本機 MySQL、Mailpit 及開發設定。 |
| repo 根目錄 | `./code/backend/.venv/Scripts/python.exe -m pytest -q tests/backend/test_client_ip.py tests/backend/test_gmail.py` |
| repo 根目錄 | `python tests/database/test_constraints.py` |
