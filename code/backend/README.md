# JoinPal Python 後端

FastAPI + SQLAlchemy Core + MySQL。React 使用 HTTP API，不在 localStorage 儲存活動或帳號資料。2026-11-10 的 Profile／時間調查及第二週缺口補完均為本機變更；本次未 push、部署或合併遠端 PR。既有線上配置參考 [部署說明](../../deploy/app/README.md) 與 [系統架構圖](../../deploy/app/ARCHITECTURE.md)，不能據此認定本次功能已上線。測試固定使用本機 Mailpit，不寄送真實 Gmail。

## 本機啟動

需要 Python 3.11 以上、Node.js 與已啟動的 Docker Desktop。首次設定：

```powershell
cd C:\Code\SE-group3-final-project\code\backend
.\setup.ps1
.\run.ps1
```

`setup.ps1` 建立隔離的 `.venv`，安裝鎖定版本、產生本機隨機資料庫密碼，啟動 Docker，再建立資料表及測試資料。既有 `.env`、帳號與活動會保留。若 PowerShell 政策不允許執行腳本，可在終端機用 `powershell -ExecutionPolicy Bypass -File .\setup.ps1` 執行本專案腳本；不需要改全機政策。

另開一個終端機啟動前端：

```powershell
cd C:\Code\SE-group3-final-project\code\frontend
npm run dev
```

之後日常啟動只需要後端 `run.ps1` 與前端 `npm run dev`。前端如尚未安裝依賴，先停止 Vite 再執行 `npm ci`。

| 服務 | 網址／連線 |
| --- | --- |
| React 網站 | http://127.0.0.1:5173 |
| API 文件 | http://127.0.0.1:8000/docs |
| 健康檢查 | http://127.0.0.1:8000/api/health |
| 本機信件收件匣 | http://127.0.0.1:8025 |
| MySQL | `127.0.0.1:3307`，資料庫 `joinpal`，使用者 `joinpal`，密碼見本機 `.env` |

本機啟動器明確使用 `--no-proxy-headers`，來源配額依實際連線端點計算，不以客戶端傳入的轉送標頭切換 IP。經 Vite 或其他反向代理的使用者可能共用代理 IP 配額。上線前需另行確認可信代理網路與標頭清洗配置；本次未變更部署設定，也未驗證 Railway 每訪客的 IP 配額。

Vite 將 `/api` 代理到 `127.0.0.1:8000`，登入 Cookie 為同源 HttpOnly Cookie。測試時請統一從 `127.0.0.1:5173` 開啟網站，與信件連結一致。

結束時在前後端終端機按 `Ctrl+C`；`docker compose stop` 可停止資料庫與收件匣。MySQL 資料存在命名 volume，停止／重啟不會清空。Mailpit 未設定持久 volume，重建容器會清空測試信件。

## 驗收方式

測試帳號為 `luffy@example.com`、`zoro@example.com`、`nami@example.com`、`sanji@example.com`，初始密碼皆為 `JoinPal-demo-2026!`。可在「開發測試工具」切換角色；這些按鈕仍透過真正的登入 API 驗證密碼。

私人房間：以索隆到「輸入房間碼」輸入 `024680`，可查看「草帽團私人出海」並報名；魯夫在主辦工作台可看到房間碼並換碼。

分享討論：demo 資料含已結束的「燈塔夕陽散步」，索隆已簽到、可到側邊欄「分享討論」發表評價；魯夫可在其活動管理頁「再辦一次」。

簽到：活動不能在簽到窗口內才發布，測試時用 `python -m app.cli demo-time <活動ID> checkin` 把已發布的活動調到可簽到（`ended` 則調到已結束，僅限開發環境）。以索隆開啟 `#/checkin/crew` 自助簽到；魯夫在 `#/hosting/crew` 查看 QR、報到狀態與人工簽到。手機掃 QR 需部署後才能實測。

指定名單：以索隆開啟通知中心，同意「草帽團指定名單航行」的邀請後報名；邀請連結由香吉士開啟會顯示找不到活動。魯夫可在該活動管理頁發邀請與撤銷。

1. 註冊新帳號 → 開啟 Mailpit → 找到對應收件人的驗證信 → 開啟信件連結 → 確認驗證。
2. 以已驗證帳號建立、儲存草稿或發布公開活動；重新整理頁面，確認資料仍在。
3. 切換索隆，以分類／關鍵字找到活動，報名 Auto 活動後應顯示已核准。
4. 索隆報名「冒險裝備工作坊」→ 待審核；切換魯夫至主辦工作台核准／拒絕，再切回索隆查看報名與通知。
5. 索隆報名「海岸健走，慢慢走就好」→ 額滿候補，顯示順位，不增加已核准人數。
6. 忘記密碼 → Mailpit 開啟重設連結 → 設定新密碼；舊密碼與舊 Session 應失效。

預設信件由 Python 經 SMTP 寄到本機 Mailpit，通常在 5 秒內出現，不會寄到外部 Email。若傳送暫時失敗，信件留在 outbox，背景工作會重試（上限 20 次），不會撤銷已建立的帳號。修復設定後可重新申請驗證／重設信。`python -m app.cli send-mail` 可立即處理尚可重試的信件。網路逾時可能發生在供應商已收信之後，因此重試可能造成重複寄送，並非 exactly-once。

## Gmail API 寄信

Google OAuth 應用程式已設為 Production；Google 應用程式驗證是另一個流程，目前未完成。僅系統信箱管理者需授權 `gmail.send`，一般註冊會員不需要授權 Google，也不讀取任何收件匣。

1. 使用 Google Cloud 的電腦版 OAuth 用戶端，將憑證存至受 Git 忽略的 `.secrets/gmail-client.json`。請限制該目錄的作業系統權限為本人與系統帳號，勿分享或提交。桌面類型僅供管理者在本機完成一次授權，之後後端使用 refresh token 寄信。
2. 執行 `.\.venv\Scripts\python scripts/authorize_gmail.py`，在瀏覽器開啟終端機列出的網址，以 `joinpalsystem@gmail.com` 授權。工具只監聽 `127.0.0.1:8765`，使用 state 與 PKCE，15 分鐘後逾時。完成後寫入 `.secrets/gmail-token.json`，不會自動啟用 Gmail，也不輸出憑證。
3. **先停止後端，檢查既有 outbox 的待寄收件者。** 避免把舊開發信件透過 Gmail 寄出。不要自動刪除、標記已寄出或重新發送既有資料。
4. 在本機 `.env` 設定 `MAIL_TRANSPORT=gmail`、`GMAIL_SENDER=joinpalsystem@gmail.com`、`GMAIL_CREDENTIALS_FILE=.secrets/gmail-token.json`，再啟動後端。驗證與重設連結仍由 `FRONTEND_URL` 產生；完整應用程式上線前保持本機網址，**不可改成只提供介紹頁的 Railway 網址**。
5. Railway 後端上線時，使用私密環境變數 `GMAIL_CLIENT_ID`、`GMAIL_CLIENT_SECRET`、`GMAIL_REFRESH_TOKEN`，並將 `GMAIL_CREDENTIALS_FILE` 留空。切勿上傳本機 `.env`、OAuth JSON 或 `.secrets`；靜態網站服務也不需要這些憑證。

Gmail 失敗時保留 outbox，僅記錄不含供應商回應的通用錯誤，不會悄悄改用 SMTP。撤銷授權、變更 Gmail 密碼等情況仍可能讓 refresh token 失效，需要重新授權。再次授權請以 `--output .secrets/gmail-token-new.json` 保存，再檢查並更換設定；工具不覆寫既有憑證。切回 `MAIL_TRANSPORT=smtp` 並重啟即可使用原本 SMTP 設定。

整合測試明確固定使用本機 SMTP，單元測試使用 HTTP 模擬，均不會因本機啟用 Gmail 而寄出真實測試信。

## API 與權限

### 本機第二週缺口補完（2026-11-10）

升級本機資料庫先執行 `.venv/Scripts/python -m app.cli migrate`，再重啟 API。此 migration 可重跑，會新增缺少的資料表，如 FR-073 的接任提名表 `ownership_nomination`，並保留既有資料。勿執行 `schema.sql` 的 DROP prologue。

- 指定活動邀請先以完整 Email／會員 ID 查到唯一 `{id, nickname}`，確認只傳 `{userId}`。查詢後即使 Email 改變或被別人使用，仍邀請所選 ID；提交時再次檢查主辦權限及目標有效資格。新邀請／Admin 查詢及寄信帳號解析將 Email 去前後空白、小寫後以 binary collation 比較，重音字母不會誤配其他帳號；限流採同一正規化規則。既有 Email 唯一性限制不變。
- 已驗證 ACTIVE ADMIN 才有「會員資料更正」入口。`POST /api/admin/members/lookup` 接受 `{reference}`，僅回傳 ID、暱稱、性別、生日；`PATCH /api/admin/members/{id}` 僅接受選填 `gender`／`birthday`、必填 `reason`（1～500 Unicode code points）及 `confirmed: true`。至少一欄實際改變，生日必須真實且不晚於台北今天；未滿 18 歲更正不改帳號狀態。交易內寫入操作者、目標、欄位名稱及原因，不複製私人前後值。沒有授權或自動升為 Admin 的 API；demo 帳號維持一般會員。
- 房碼只計錯誤（含字串格式、數字、null、陣列等無效 code 值），未授權請求與成功驗證不計入。第 5 次錯誤提交仍回傳通用找不到訊息，之後 300 秒內即使正確碼也回傳 429；到期當秒可再驗證。資料庫列鎖使計數跨工作程序一致，錯誤回應不回滾已記錄嘗試，其他帳號功能不受影響。房碼驗證與寄信請求另執行有索引的有界清理：每次至多 8 個到期 gate、每 gate 至多 32 筆過期嘗試，略過被其他交易鎖住的 gate，保留仍有效的一小時視窗與封鎖。既有安裝重跑 migrate 會加上 cleanup_after 欄位與索引。
- 註冊驗證、重寄驗證及密碼重設採標準化 Email／用途的滾動一小時 3 次、兩次受理至少 120 秒；來源 IP 跨上述寄信及換信箱共用滾動 60 秒 15 次。不存在的信箱也計入，已知／未知回覆相同；IP 被拒一律 429，不信任 `X-Forwarded-For`。受限請求不發新 token、不撤舊 token、不排寄信；註冊無法排驗證信時整筆回滾。換信箱另保留已登入帳號的既有限制。
- `GET /api/notifications` 僅回傳本人 `{userId, notifications}`；前端約每 2 秒輪詢，完成後才排下一次，錯誤可恢復。既有每 15 秒全狀態刷新保留並跳過重疊的背景要求；新邀請必要時刷新行動資料。已讀操作立即更新畫面，失敗只撤回該操作未成功的部分；背景刷新、並發成功及身分切換不恢復舊私人狀態。所有請求採 10 秒逾時。
- PR 18 `a045b5f2910816de17ee3927396680c64f18d9a4`、PR 19 `1742552b4e79c0d54b45505dc81f1f90f1f773db` 已依序以本機 merge 保留歷史。探索保留四種排序及狀態篩選，預設排除已結束；「我的報名」仍可進入已結束活動，SCHEDULED 顯示即將開放報名。

本機功能測試與攔截 API 的瀏覽器回歸結果詳見 [驗證紀錄](../../_bmad-output/implementation-artifacts/week-two-gap-verification.md)。攔截 API 的到達測試不是 Railway 負載 P95；千人負載、實體手機、備份及正式部署仍為獨立營運驗收。

### 本機新增：Profile 與時間調查（2026-11-10）

本次改動僅在本機實作與驗證，尚未部署。沿用既有 MySQL 的 Profile、Email 驗證、調查及房間碼資料表，沒有新增破壞性 migration；不要在既有資料庫執行 `schema.sql` 的 DROP prologue。

- 側邊欄「我的 Profile」可分別儲存公開暱稱／自介／所在地及私人真實姓名。性別、生日只能檢視，需由 Admin 更正。活動與分享主辦暱稱可連到公開 Profile。
- 換 Email 須確認目前密碼，原信箱保留至新信箱驗證完成；重寄撤銷前一封連結，換信箱成功撤銷密碼重設連結並通知舊地址，重設密碼撤銷待驗的換信箱連結。跨帳號驗證回傳 `sessionMatch`，不建立或切換 Session。
- 「時間調查」支援公開、私人房間、指定名單；1～5 日期、每日期一段半小時範圍、結束可選 24:00。名單需先查詢完整 Email／會員 ID，確認暱稱後加入；開放後只可改主題、描述。
- 點選／滑鼠拖曳矩形時段後明確儲存；空選擇另要求確認，仍算一份回覆。普通會員只能取得本人時段，建立者／Admin 才收到各時段數量與獨立回覆名單，沒有個人對應時段資料。
- 私人房碼入口自動導向活動或調查。調查邀請顯示於「時間調查」清單，僅受邀帳號能接受／拒絕；轉傳調查網址不授予權限。
- 截止後只有建立者能選同一候選日的連續區間轉成新活動草稿；每次轉換建立不同草稿、保留 `source_poll_id`、不建立報名。活動發布先顯示資訊確認頁，可返回編輯；最終提交仍由伺服器重新驗證。

新增 API：

| 方法／路徑 | 用途 |
| --- | --- |
| `GET /api/profiles/{id}` | 僅公開 Profile 投影 |
| `PATCH /api/profile` | 本人公開欄位；省略保留、明確空值清除選填資料 |
| `PATCH /api/account/name` | 本人私人真實姓名 |
| `POST /api/account/email-change` | `{email, password}`，寄送單次 30 分鐘驗證鏈 |
| `GET /api/polls`、`GET /api/polls/{id}` | 有存取權的調查清單／詳情；依身分裁剪回應 |
| `POST /api/polls/invitees/preview` | `{reference}`，完整 Email 或公開會員 ID 解析 |
| `POST /api/polls` | 完整驗證後直接開放，不儲存調查草稿 |
| `PATCH /api/polls/{id}` | 僅建立者修改 title／description |
| `PUT /api/polls/{id}/reply` | `{slotIds, confirmed: true}` 替換本人整份回覆 |
| `POST /api/poll-invitations/{id}/accept`、`decline` | 受邀帳號於截止前回覆一次 |
| `POST /api/polls/{id}/convert` | `{slotIds}`，建立者於截止後產生新活動草稿 |

`POST /api/rooms/verify` 保留活動回應 `{eventId}`，並支援調查回應 `{pollId}`。所有調查 API 要求有效已驗證會員，沿用 CSRF／Cookie 防護；邀請查詢及換信箱使用速率限制。建立調查每帳號 5 分鐘最多 10 次；提交名單只接受已查詢確認的會員 ID，不能直接批量提交 Email 繞過查詢限制。既有 64 KiB 請求限制約束傳輸大小，不新增 FORM-1.0 未定義的名單總人數上限。

驗證命令：後端 `.venv/Scripts/python -m pytest -q`、前端 `npm test` 與 `npm run build`。[test_profile_polls.py](../../tests/backend/test_profile_polls.py) 以獨立瀏覽器 Cookie、隨機 disposable MySQL 資料庫與本機 SMTP Mailpit 檢查身分、欄位權限、Email 憑證、三種存取、回覆隱私、截止／轉換、並行回覆與 Email／房間碼競爭。測試不使用正式資料或真實 Gmail。

### 既有 API

| 方法／路徑 | 用途 |
| --- | --- |
| `GET /api/state` | 前端初始化／刷新：公開活動、必要公開暱稱、本人或主辦可見的報名、本人通知 |
| `POST /api/auth/register` | 註冊、建立未驗證 Session、排入驗證信 |
| `POST /api/auth/login`、`logout` | 登入／登出 |
| `POST /api/auth/verification-email`、`password-email` | 重寄驗證／申請密碼重設；回覆不揭露帳號是否存在 |
| `POST /api/auth/verify`、`reset-password` | 消耗一次性憑證 |
| `POST /api/events` | 建立草稿或發布；`{values, publish}` |
| `PUT /api/events/{id}` | 完整編輯表單；`{values, publish}`，非部分 PATCH |
| `POST /api/rooms/verify` | 會員輸入六位房間碼取得私人活動／調查存取；`{code}`，同帳號跨活動／調查共享滾動 60 秒錯誤次數，第 5 次錯誤後鎖定新的驗證 300 秒 |
| `POST /api/events/{id}/room-code` | 建立活動的現任 Owner 換碼；`{code}`，舊碼永久失效 |
| `POST /api/events/{id}/invitations/preview` | Owner 以完整 Email 或會員 ID 精確查詢；`{reference}` → `{id, nickname}` |
| `POST /api/events/{id}/invitations` | Owner 確認所選帳號 ID；`{userId}`，重新檢查權限與資格，不再次解析 Email；草稿發布時才通知 |
| `POST /api/invitations/{id}/accept`、`decline` | 受邀者本人同意／拒絕，至報名截止為止 |
| `POST /api/invitations/{id}/revoke` | Owner 撤銷，至活動開始前 30 分鐘為止；有效報名一併取消並通知 |
| `POST /api/events/{id}/check-in` | 本人自助簽到；已簽過則回傳原本的簽到時間 |
| `POST /api/registrations/{id}/check-in` | 主辦人工簽到，寫入稽核紀錄 |
| `GET /api/board` | 分享討論：可公開的評價（公開活動附地區與活動連結；私人／指定名單活動僅顯示名稱、主辦暱稱、貼文與星等；不附活動介紹），以及本人可評價的活動 |
| `POST /api/events/{id}/reviews` | 發表評價；活動結束且本人已核准並簽到，每人每場一篇有效評價 |
| `PUT /api/reviews/{id}`、`POST /api/reviews/{id}/delete` | 作者本人修改或刪除；自刪可重發，管理刪除不可重發 |
| `POST /api/events/{id}/repeat` | 現任 Owner 再辦一次：建立新草稿，複製設定、共同主辦與未撤銷的指定名單，不複製時間、房間碼、報名、簽到與評價 |
| `POST /api/events/{id}/registrations` | 報名；未取得存取資格的受限活動回傳 404，指定名單須先同意邀請 |
| `POST /api/registrations/{id}/review` | 主辦審核；`{decision, reason}` |
| `POST /api/notifications/read-all` | 本人全部已讀 |
| `POST /api/notifications/{id}/read` | 本人單筆已讀 |

所有寫入請求須帶 `X-JoinPal-Request: 1`；瀏覽器 Origin 須符合 `.env` 的 `ALLOWED_ORIGINS`。API 文件可查看 schema，手動呼叫寫入 API 時也須提供此 header。錯誤使用 `{message, fields}`；不回傳密碼、雜湊、Session 或信件 token。

公開回應只提供會員 ID、暱稱與顯示色。活動人數由資料庫彙總；不以公開全部報名者資料的方式計算。本人可見自己的資料；主辦／協辦可見自己活動報名者的真實姓名、Email 與性別，但看不到生日。草稿只對主辦團隊顯示。

密碼使用 Argon2 雜湊。登入 Session 與驗證／重設 token 僅存 SHA-256 雜湊；信件 outbox 寄送前暫存完整信文，成功後清除信文。驗證／重設 token 30 分鐘到期且限用一次；重寄撤銷前一連結；重設密碼撤銷該帳號全部 Session，並保留停權狀態。

報名、審核與修改容量均使用 MySQL 交易，先 `SELECT ... FOR UPDATE` 鎖定活動列，再檢查重複報名與當下名額；正取及尚未到期的保留名額都納入容量計算。Manual 待審不占名額；核准時額滿則候補。候補順位依原始報名時間與 ID 排序。日期輸入及 MySQL DATETIME 遵循既有 schema 的台灣時間，API 回傳 Unix 毫秒值。

## 資料庫與專案結構

初始化沿用 [schema.sql](../database/schema.sql) 的 29 張表及初始選項。**不要直接執行該檔：其開頭包含 DROP DATABASE。** `python -m app.cli migrate` 只取 CREATE TABLE 與種子 INSERT，改成非破壞式建立／插入；不執行 DROP、CREATE DATABASE 或 USE。它不會自動替既有資料表變更欄位型別；未來 schema 更動須新增明確 migration。

後端另加 `api_session`、`api_rate_limit`、`api_mail_outbox`、`api_schema_migration`、`api_rolling_gate`、`api_rolling_attempt` 六張技術資料表，未更動隊友的原始 schema。`seed` 僅補不存在的固定測試帳號／活動，不覆寫密碼、日期或報名紀錄，也不提供 HTTP 清空資料庫功能。

```mermaid
flowchart LR
  Browser[React 瀏覽器] -->|同源 /api| Vite[Vite 開發代理]
  Vite --> API[Python FastAPI]
  API -->|SQLAlchemy / 交易與列鎖| DB[(MySQL)]
  DB --> Outbox[Python 信件背景工作]
  Outbox -->|SMTP| Mailpit[本機 Mailpit 收件匣]
```

- `app/domain.py`：欄位及狀態規則。
- `app/service.py`：權限、交易、資料裁切、帳號／報名操作。
- `app/main.py`：HTTP API、Cookie、錯誤處理、寄信背景工作。
- `app/db.py`：資料庫連線與非破壞式初始化。
- `app/mail.py`：SMTP／Gmail outbox 寄送；`app/gmail.py`：Gmail API 傳送。
- `scripts/authorize_gmail.py`：管理者一次性本機 OAuth 授權工具。
- `app/cli.py`、`data/demo.json`：初始化與本機種子資料。

## 測試

從 repo 根目錄執行 [tests/run_local.py](../../tests/run_local.py) 可啟動隔離 MySQL／Mailpit，並為本次執行產生報告。環境與參數見 [tests/README.md](../../tests/README.md)。

若已啟動本機開發用 MySQL 與 Mailpit，可在 `code/backend` 直接執行 pytest，測試會從根目錄的 `tests/backend` 收集。

```powershell
.\.venv\Scripts\python -m pytest -q
```

整合測試會使用 `.env` 的本機 root 密碼建立隨機 `joinpal_test_<uuid>` 資料庫，完成後只移除該測試資料庫，不清除 `joinpal`。測試需要 MySQL 與 Mailpit 開啟，並會在 Mailpit 留下測試信件。

既有整合測試涵蓋評價分享（資格、唯一、自刪重發、遮罩、下架隱藏）、再辦一次、簽到（窗口界線、資格、重複與同時簽到、人工簽到稽核）、資料裁切、私人活動隱藏與房間碼（唯一、不回收、換碼、重試限制）、指定邀請（轉傳、拒絕重邀、遭拒重申請、撤銷、草稿名單）、SMTP 驗證、密碼重設、未知欄位及跨站請求、Auto／Manual、並行搶最後名額、重複提交、草稿與編輯、過期憑證、初始化保留資料、正式模式關閉測試入口、獨立截止時間、協辦權限、拒絕保留歷史、重寄冷卻及 Email 唯一性。

目前依賴的 Starlette TestClient 對 httpx 相容層會出現一則 deprecation warning，不影響測試結果；鎖定版本在 `requirements.lock.txt`。前端仍保留原有 13 項 domain／舊 mock 回歸測試，實際網站只載入 HTTP adapter。

## 之後上線

本次第二週功能保留在本機，尚未更新既有 Railway 版本；完整應用程式的部署設定見 [部署說明](../../deploy/app/README.md)。之後上線使用獨立正式資料庫，不執行 demo seed，設定 `APP_ENV=production`、`DEV_TOOLS=false`、`COOKIE_SECURE=true`，以及 HTTPS 的 `FRONTEND_URL`／`ALLOWED_ORIGINS`。關閉測試工具不會刪除已存在的測試帳號。

後端可在前端 build 完成後直接提供 `code/frontend/dist`，供同源 HTTPS 部署。此次新增的 Admin 頁面僅處理性別／生日更正；遞補邀請處理、投票、檢舉及完整管理後台仍不在本次範圍。

實作參考：[FastAPI Cookie](https://fastapi.tiangolo.com/advanced/response-cookies/)、[SQLAlchemy MySQL](https://docs.sqlalchemy.org/en/20/dialects/mysql.html)、[SQLAlchemy SELECT / FOR UPDATE](https://docs.sqlalchemy.org/en/20/core/selectable.html)。
