# 第三週一般優先功能本機驗證

基底為 PR 28 的 `3e61d3c8af4d1318c88a81c908278bbc4e25e2eb`。本輪以獨立 worktree、localhost MySQL 3310 的拋棄式 schema、Mailpit、Chromium 與 production bundle 驗證。PR 28 的既有 GCP 紀錄僅適用該版。本機新增功能未部署。

| 範圍 | 驗證方式與觀察 |
| --- | --- |
| FR-010/011 | `test_engagement.py` 驗證會員只能控制本人的收藏、重複寫入及刪除、不同帳號切換、草稿與下架拒絕、房碼更換及邀請撤銷後清單排除。撤權保留原關聯。瀏覽器從探索卡片收藏，重新載入，前往詳情取消及重新收藏，換帳號再檢查清單。 |
| FR-020 | 既有 PR 28 任命、移除、保留歷史、四人上限與資格檢查由 `test_cohost_audit.py` 等回歸測試覆蓋。當次執行的共辦相關子集共 31 項通過，詳見 `baseline-cohost.log`。 |
| FR-021 | 保留原有權限路徑。另有 `test_cohost_week_three_permissions.py` 檢查共辦編輯、人工簽到與解除後拒絕。主辦頁讓目前的 Owner 或共辦使用活動公告。 |
| FR-074/F22/BR-035 | 真實 MySQL 固定三類收件者、排除拒絕／取消及尚未報名受邀者與其他活動、預覽後重算、序列化與交易回滾、空收件集合、標題／本文字數和 Unicode、來源、發送／送達／已讀、身分及下架拒絕。Chromium 在模擬 API 上從共辦頁預覽、確認送出與查看紀錄。 |
| FR-019 | `hosting.py` 未列入產品差異。Hosting.jsx 只於管理頁插入公告元件及匯入；原草稿刪除控制未修改。 |

## 本機測試與證據

- `tmp/run-tests.ps1 -Tests tests/test_engagement.py` 在獨立 MySQL 執行。10 項測試通過。已知 Starlette/httpx 棄用警告來自既有依賴。
- `npm run test:browser -- engagement.spec.js`，2 項 Chromium 流程通過。瀏覽器測試使用攔截 API，資料庫持久性由後端測試驗證。
- `npm run build` 成功產生 production bundle。全套測試與最終授權邊界由協調者補登。
- 原始量測與圖檔放在忽略追蹤的 `output/playwright/week-three-general/`。完整三寬截圖可於 `before-explore`、`before-hosting`、`after-explore`、`after-hosting` 和 `after-favorites` 查看。
- 公告草稿、取消與已結束狀態的政策待產品確認。此處的通過數尚未證明這三態的最終規則。

## 介面檢視

Design Taste 的 community app 抽得 Accent ladder，seed 1936472143，保留原配色／字體，未重抽。使用既有活動卡片的照片與書籤呈現收藏，管理頁保留原本工具順序。檢視使用單場活動的固定 API 資料，基底探索卡片呈現預設插畫，after 資料使用 sea 圖；兩者皆為既有資產。透過五張 contact sheets 開啟查閱全部 30 張 fold／整頁圖，包含 1440、768、390px。公告對話框以互動測試驗證，未在此三寬截圖組內。

ROUND 1

Seen in one second — 收藏清單標題和活動卡片清楚，管理頁的撰寫與紀錄按鈕在同一區。

Idea — 探索和回訪沿用同一張活動卡片，主辦人的發送操作留在活動管理頁。

Live thing — 真實前端從目前快照投影收藏按鈕狀態。發送與紀錄以 API 更新。

Layout words by section — 探索沿用照片與卡片格、收藏沿用卡片格、主辦工作台依原順序垂直排列。

Scores — design 8 · usability 8 · creativity 7 · content 8 → overall 7.8。分數為本機目視判斷。

Caps applied — 固定資料僅一場活動，圖檔不涵蓋大型清單。

1. 探索 390px 標題 31px 觸發既有 app-title-size 警示，前後皆 0 FAIL、1 WARN，沿用核准首頁設計。
2. 收藏 1440px 的單卡資料讓右半部留白，0 FAIL、1 WARN。使用相同卡片寬度，在真實會員擁有更多收藏時依格線排列。
3. 主辦工作台在 768px 仍會將活動標題換行。基底與 after 版均可讀；兩版量測均 0 FAIL、0 WARN。

## 獨立審查修正後

- 公告預覽產生的確認識別碼沿用現有公告主鍵。同一預覽在回應遺失後重送，以原收件數回應，並比對事件、發送者與內文。不同預覽可分開發送。
- 公告交易持有活動鎖；遇到正更新報名的收件者會釋放該次交易，再重新讀取收件集合。有界重試用盡後回應可重試，沒有部分通知。
- 私人活動依現有權限批次比對。換碼後，仍有有效報名者保有存取權；取消該報名且沒有其他現行權限時，報名歷史可見、該活動退出收藏清單。公開活動依原有公開權限仍可收藏。
- 修正後定向後端共 12 項、Chromium 3 項通過。兩個通知 API 的公告來源、完整多行本文及讀取統計、權限撤銷後清除紀錄、欄位焦點及窄螢幕標題均有驗證。
- Production 版的撰寫、預覽及收件者通知各在 1440/768/390px 目視，另有九張圖。全套前端單元 29 項、Chromium 59 項通過，production build 成功。證據分別存於 final-unit.log、final-browser.log、final-build.log。
- 全套後端 MySQL 301 項通過，耗時 251.31 秒，僅既有 Starlette/httpx 棄用警告。另在完整套件收集後補入的 history-only 案例已單獨執行通過。原始結果在 final-backend.log。兩個隔離容器已停止，保留原有資料卷，測試用前／後版本服務已關閉。
