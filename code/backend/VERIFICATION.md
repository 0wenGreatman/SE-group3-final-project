# 本機前後端驗收紀錄

後續 2026-11-02 Railway 正式站與 Gmail 驗收，以及第一週規格缺口，見 [線上驗收紀錄](../../deploy/app/WEEK-ONE-ACCEPTANCE.md)。以下保留 11/01 本機測試當時的結果。

驗收日期：2026-11-01（台灣時間）。環境為 React / Vite、Python 3.11、FastAPI、MySQL 8.4 與 Mailpit。這是本機整合驗收，尚未部署 Railway 或驗證外部信箱投遞。

## 自動檢查

- `python -m pytest -q`：12 項後端整合測試通過；使用獨立隨機 MySQL 測試資料庫，含 SMTP、權限及並行名額檢查。存在一則已知 Starlette / httpx 棄用警告。
- 前端 `npm test`：13 項既有 domain / mock 回歸測試通過；這組測試本身不代表 HTTP 串接驗收。
- 前端 `npm run build`：成功。
- `setup.ps1` 在既有環境重跑成功，未覆寫既有活動、帳號或報名。
- `git diff --check`：通過。

## Playwright 真實瀏覽器驗收

使用 Playwright CLI 控制 Chrome，從 `http://127.0.0.1:5173` 操作，未攔截或模擬 API 回應。

| 流程 | 實際結果 |
| --- | --- |
| 註冊 → Python SMTP → Mailpit → 點信件連結 | Email 驗證成功，會員狀態更新 |
| 發布「後端連線驗收：河岸散步」 | 建立 API 回應 201；重新整理後可搜尋並開啟 |
| 切換索隆 → 報名該 Auto 活動 | 報名 API 回應 201；顯示正式加入，重新整理保留 |
| 依工作坊分類搜尋 → 申請「冒險裝備工作坊」 | 顯示待審核 |
| 切換魯夫 → 主辦工作台 → 核准索隆 | 審核 API 回應 200；名單及人數更新 |
| 切回索隆 → 通知中心 → 全部已讀 | 收到核准通知，已讀 API 回應 200，未讀數更新 |
| 報名已額滿的「海岸健走，慢慢走就好」 | 顯示候補順位 1，正取仍為 2 / 2 |
| 390 × 844 手機視窗 → 我的報名 → 重新整理 | 兩筆已核准、一筆候補及順位正確顯示 |

網路紀錄確認瀏覽器多次從 `/api/state` 取得 200 回應，建立、報名、核准與已讀均呼叫實際後端。一次驗收操作過早重新整理，取消了當時的 state 請求；後續重新讀取成功，資料仍存在。最終頁面 Console 為 0 errors / 0 warnings。

截圖位於本機（`output/` 不納入 Git）：

- `output/playwright/api-created-event.png`：發布後重新讀取的活動。
- `output/playwright/api-manual-approved.png`：主辦核准後的名單。
- `output/playwright/api-registrations-mobile.png`：手機版報名狀態與候補順位。

瀏覽器驗收留下的測試活動及報名保留在本機資料庫，方便直接查看結果。啟動方式、測試帳號、API 及目前範圍見 [README](README.md)。
