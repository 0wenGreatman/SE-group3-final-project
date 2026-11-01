# JoinPal 前端初版

React + JavaScript + Vite，依第一週公開招募與報名流程製作。採用新的響應式介面，原始 `mockups/index.html` 保留作為參考。

目前可在同一瀏覽器完成流程 A。帳號、活動、報名、通知及示範信件儲存於 localStorage；登入狀態儲存於 sessionStorage。**目前沒有串接 Python、MySQL、真實寄信服務或 Railway。**

## 本機啟動

建議使用 Node.js 22.12 以上版本；本次驗證環境為 Node.js 22.21.1。

```powershell
cd C:\Code\SE-group3-final-project\code\frontend
npm ci
npm run dev
```

開啟終端機印出的網址，預設為 http://127.0.0.1:5173/ 。不需要 `.env`、資料庫或寄信帳號。

日常啟動只需 `npm run dev`；首次安裝或依賴更新後才需要 `npm ci`。Windows 上重新安裝前，請先在執行 `dev` 或 `preview` 的終端機按 `Ctrl+C` 停止服務，否則使用中的 Rolldown `.node` 檔案可能造成 `EPERM unlink`。

```powershell
npm test
npm run build
npm run preview
```

`build` 產生 `dist/`；`preview` 用於本機確認正式建置，並非正式部署伺服器。頁面使用 hash 路由，重新整理子頁面不需要伺服器額外處理路由。

## 流程 A 驗收

左側「前端試用工具」可切換測試帳號、查看示範收件匣、重置本機資料；手機版請先開啟右上選單。資料重置只影響本專案的 localStorage / sessionStorage key。

| 帳號                | 用途                                 |
| ------------------- | ------------------------------------ |
| `luffy@example.com` | 魯夫，出海一日遊與冒險裝備工作坊主辦 |
| `zoro@example.com`  | 索隆，參與者                         |
| `nami@example.com`  | 娜美，海岸健走與讀書會主辦           |
| `sanji@example.com` | 香吉士，其他活動主辦及預設待審者     |

預設密碼均為 `JoinPal-demo-2026!`。試用工具可直接切換上述帳號，亦可從登入頁輸入帳密；若重設過密碼，應使用新密碼。

1. **註冊與驗證**：建立新帳號，填寫真實姓名、暱稱、Email、密碼、生日、性別。到試用工具的示範收件匣開啟驗證連結，再確認驗證。未驗證前無法建立或報名活動。
2. **主辦建立發布**：以魯夫或已驗證的新帳號進入「發起一場活動」，填寫分類、地區、地點、時間、容量及 Auto / Manual 模式；可先存草稿，再發布。發布後會出現在探索頁及主辦工作台。
3. **搜尋與 Auto 報名**：切換索隆，以分類／關鍵字／地區／日期尋找活動；報名「出海一日遊」，確認後應顯示已核准，且人數增加。在「我的報名」及「通知中心」可看到結果。
4. **Manual 待審與核准**：索隆報名「冒險裝備工作坊」，狀態為待審核且不占名額。切換魯夫 → 主辦工作台 → 管理該活動 → 核准索隆。切回索隆後查看已核准與通知。拒絕時必須填寫原因，報名者可看到原因。
5. **額滿候補**：索隆報名已滿 2 人的「海岸健走，慢慢走就好」，應進入候補並顯示順位，不增加已核准人數。Manual 核准時若已額滿，也會轉候補。
6. **忘記密碼**：登入頁申請重設密碼，在示範收件匣開啟連結；成功後原登入狀態失效，使用新密碼重新登入。驗證與重設連結限一次使用、30 分鐘有效，重新寄發會撤銷舊連結。

預設活動日期依首次初始化當日產生。若過幾天再演練導致報名截止，可由試用工具重置。

## 已實作的主要規則

- FORM 欄位驗證：18 歲、密碼 15–64 字元、分類 1–3 項、容量 1–9,999，以及必填、字數、日期與 Email 格式。
- 台灣時間 UTC+8：報名開始 < 報名截止 ≤ 活動開始前 90 分鐘；活動開始 < 結束。審核與發布後可編輯範圍另依活動開始前 30 分鐘截止判定。
- 主辦／協辦不能報名自己的活動；有效報名不得重複。待審與候補不占正式名額。
- 活動列表的多分類採 OR 篩選且去重，支援關鍵字、地區、活動類型、日期範圍及排序。
- 已發布活動限制修改開始／結束時間、報名開始及核准方式；容量不能小於已核准人數；報名截止可在規定時間內延長。地點／地區異動會產生通知。
- 主辦名單提供真實姓名、暱稱、Email、性別；不顯示生日。

## 程式分工與後續串接

| 檔案                           | 用途                                         |
| ------------------------------ | -------------------------------------------- |
| `src/App.jsx`                  | 路由、登入狀態、導覽與操作回饋               |
| `src/pages/Explore.jsx`        | 探索、活動詳情、我的報名、通知               |
| `src/pages/Hosting.jsx`        | 活動表單、工作台、名單審核                   |
| `src/pages/Account.jsx`        | 註冊／登入／驗證／密碼重設、試用工具         |
| `src/domain.js`                | 表單規則、時間、狀態及純函式                 |
| `src/repository.js`            | 本機資料操作介面，未來替換成 Python API 呼叫 |
| `src/seed.js`                  | 測試帳號與情境資料                           |
| `src/ui.jsx`、`src/styles.css` | 共用元件及響應式樣式                         |
| `tests/flow-a.test.js`         | 13 項規則與流程測試                          |

後端串接時，將 `register`、`login`、`requestMail`、`verify`、`resetPassword`、`saveEvent`、`apply`、`review`、`markRead` 等操作對應到伺服器 API，並將現在同步的讀取／操作改為非同步狀態。API 路徑與 schema 尚未凍結。

目前權限與容量檢查只是讓前端演練符合規則，不能作為正式安全控制；localStorage 不提供跨裝置同步或多使用者交易鎖定。正式帳密驗證、寄信、token、授權、MySQL 交易及併發名額檢查均須由 Python 後端實作。正式部署時須移除示範收件匣與直接切換帳號功能。

本次不包含完整私人房間／邀請、候補邀請遞補、簽到、投票、評價、後台管理、個人資料修改與換信箱。

## 規格與驗證紀錄

- [PRD](../../_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/prd.md)
- [FORM 欄位規格](../../_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/form-field-spec.md)
- [原始介面參考](../../_bmad-output/planning-artifacts/ux-designs/ux-SE-final-project-2026-10-25/mockups/index.html)
- [視覺設計決策](DESIGN-NOTES.md)

自動化測試涵蓋註冊／驗證、重複報名與主協辦限制、Auto、Manual、候補、拒絕再報名、截止邊界、欄位格式、活動編輯通知、篩選、密碼重設與 token 有效期。實際瀏覽器另走過註冊驗證、新建並發布活動、搜尋及 Auto 報名、Manual 審核與通知、額滿候補；檢查桌機 1440px、平板 768px、手機 390px 的畫面。檢查截圖在根目錄 `output/playwright/`，不納入 git。

## 圖片與字型

字型為本機套件提供的 Instrument Sans 與 Noto Sans TC，圖示為 Lucide。活動圖片為情境示意，並非對應台灣活動的實拍照片。四張照片下載自 Unsplash：

- 海岸：<https://images.unsplash.com/photo-1471922694854-ff1b63b20054>
- 森林：<https://images.unsplash.com/photo-1472396961693-142e6e269027>
- 旅途：<https://images.unsplash.com/photo-1500530855697-b586d89ba3ee>
- 書架：<https://images.unsplash.com/photo-1507842217343-583bb7270b66>

其他 SVG 圖像為本次專案繪製。

視覺調整後，工作坊、健走、桌遊與交流活動改用對應主題的情境照片；作者與來源見 [圖片來源](public/image-credits.html)。原本的公路、森林照片與桌遊／旅行插畫保留於專案，但不再用於這四場活動。全部照片皆不代表實際示範活動的場地或參與者。

改版前的可回復版本為 commit `1310e90`，備份分支 `checkpoint/frontend-before-visual-refinement`。目前首頁縮短介紹區，手機使用「全部分類」展開全部選項；分類仍為多選 OR，收合不會清除篩選條件。
