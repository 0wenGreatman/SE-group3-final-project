# JoinPal React 前端

React + JavaScript + Vite，已連接 Python FastAPI 與 MySQL。活動、帳號、報名與通知皆透過 `/api` 讀寫；重新整理或換瀏覽器仍可讀取伺服器資料。原始 `mockups/index.html` 保留作為設計參考。

## 本機啟動

先依 [後端說明](../backend/README.md) 啟動 MySQL、Mailpit 與 Python API；首次可執行 `code/backend/setup.ps1`，之後執行 `code/backend/run.ps1`。

另開終端機：

```powershell
cd C:\Code\SE-group3-final-project\code\frontend
npm ci
npm run dev
```

Node.js 建議 22.12 以上。日常只需 `npm run dev`；Windows 上執行 `npm ci` 前應先按 `Ctrl+C` 停止 Vite，以免 Rolldown 被鎖定造成 `EPERM unlink`。

網站預設為 http://127.0.0.1:5173/ ，`vite.config.js` 將 `/api` 代理至 http://127.0.0.1:8000 。前端不需要資料庫密碼或 `.env`。登入採 HttpOnly Cookie；後端離線時會顯示重新連線，不會退回模擬資料。

## 流程 A 驗收

「開發測試工具」可切換測試角色與開啟 Mailpit。初始密碼皆為 `JoinPal-demo-2026!`，切換按鈕也會呼叫真正的登入 API。

| 帳號                | 用途                                 |
| ------------------- | ------------------------------------ |
| `luffy@example.com` | 魯夫，出海一日遊、冒險裝備工作坊主辦 |
| `zoro@example.com`  | 索隆，參與者                         |
| `nami@example.com`  | 娜美，海岸健走、讀書會主辦           |
| `sanji@example.com` | 香吉士，其他主辦及預設待審者         |

1. 註冊新帳號，到 [Mailpit](http://127.0.0.1:8025/) 開啟對應驗證信，點擊連結並確認驗證。
2. 已驗證帳號建立草稿或發布公開活動；重新整理後確認資料仍存在。
3. 索隆依分類／關鍵字搜尋，報名 Auto 活動後查看已核准。
4. 索隆報名「冒險裝備工作坊」後為待審核；切換魯夫至主辦工作台核准／拒絕，再切回索隆查看結果及通知。
5. 報名額滿的海岸健走，確認候補狀態與順位。
6. 從忘記密碼申請重設，至 Mailpit 開啟連結；重設成功後使用新密碼登入。

本機測試使用 Mailpit；正式 Google Cloud 服務已串接 Gmail API，已關閉開發測試帳號入口。請勿將下列本機 demo 帳號當成線上帳號。舊版 localStorage 的帳號、活動不會自動匯入 MySQL，也不會被清除。資料庫沒有網頁一鍵重置功能。

## 程式結構

| 檔案                                    | 用途                                                 |
| --------------------------------------- | ---------------------------------------------------- |
| `src/App.jsx`                           | 路由、非同步讀取與刷新、連線錯誤、登入狀態及操作回饋 |
| `src/repository.js`                     | HTTP API adapter；唯一正式資料來源                   |
| `src/pages/Explore.jsx`                 | 探索、詳情、我的報名、通知                           |
| `src/pages/Hosting.jsx`                 | 活動表單、主辦工作台及審核                           |
| `src/pages/Account.jsx`                 | 註冊／登入／驗證／重設及開發工具                     |
| `src/domain.js`                         | 前端欄位檢查、顯示狀態、篩選；後端仍重新驗證         |
| `src/mock-repository.js`、`src/seed.js` | 舊本機資料層，只供回歸測試，不載入網站               |
| `src/ui.jsx`、`src/styles.css`          | 共用元件與響應式樣式                                 |

公開人數與個人候補順位由 API 回傳，前端不需要下載全站的報名者個資。API 的 `{message, fields}` 錯誤會顯示在表單或操作對話框。登入後與資料異動後會重新讀取，背景每 15 秒刷新一次。

## 檢查

```powershell
npm test
npm run build
npx playwright install chromium
npm run test:browser
```

`npm test` 執行 21 項前端規則／選取與舊 mock 回歸測試。`npm run test:browser` 執行 7 項可重現的 Chromium 瀏覽器回歸測試，啟動獨立 `127.0.0.1:5184` Vite，攔截所有 `/api` 請求，不連資料庫、不寄信、不操作使用者的瀏覽器。涵蓋真實滑鼠矩形拖曳／縮選、Space、pointercancel／失焦、空回覆取消／確認與重載、統計刷新保留未存選擇、Modal 錯誤、延遲回應下的身分切換、密碼重設成功及發布預覽焦點。失敗 trace 存於根目錄 `output/playwright/profile-polls/`，不納入 git。

這些 mocked API 瀏覽器測試不取代真實 HTTP／MySQL／SMTP 證據；後端整合測試與本次實際瀏覽器驗收另記於 [_bmad-output 驗證報告](../../_bmad-output/implementation-artifacts/verification-14-profile-time-polls.md)。

`npm run preview` 可以預覽 build 並代理 API；不是正式部署伺服器。時間調查已納入本次實作；一般 Admin 管理後台仍不在本次範圍。

## 規格

- [PRD](../../_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/prd.md)
- [FORM](../../_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/form-field-spec.md)
- [原始介面](../../_bmad-output/planning-artifacts/ux-designs/ux-SE-final-project-2026-10-25/mockups/index.html)
- [視覺設計紀錄](DESIGN-NOTES.md)

## 圖片與字型

字型為本機套件提供的 Instrument Sans 與 Noto Sans TC，圖示為 Lucide。活動圖片為情境示意，並非對應台灣活動的實拍照片。四張照片下載自 Unsplash：

- 海岸：<https://images.unsplash.com/photo-1471922694854-ff1b63b20054>
- 森林：<https://images.unsplash.com/photo-1472396961693-142e6e269027>
- 旅途：<https://images.unsplash.com/photo-1500530855697-b586d89ba3ee>
- 書架：<https://images.unsplash.com/photo-1507842217343-583bb7270b66>

其他 SVG 圖像為本次專案繪製。
