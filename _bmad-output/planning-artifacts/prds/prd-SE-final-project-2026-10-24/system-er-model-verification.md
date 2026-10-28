# 完整系統 ER Model 同步驗證

## 最新增補：ER-1.1（2026-10-28）

需求基線 V5.4 新增 FR-078。整合圖為 28 實體、61 關聯／FK；新增 PASSWORD_RESET 與 USER 的一對多關聯，帳號子系統加入同一實體與關聯，其他五張子系統圖碼保留。Notion 精確寫入成功且無警告；靜態預檢與限制見 [password-reset-verification.md](password-reset-verification.md)。本次未進行額外回讀、Mermaid 視覺驗收或軟體測試。

## 歷史：ER-1.0（2026-10-24）

- 日期：2026-10-24（Asia/Taipei）。
- Notion頁面：https://app.notion.com/p/3f901a2a057480f48504ecc138550a81?pvs=204
- 章節：第七節「完整系統 ER Model 與子系統 ERD」。
- 模型版本：ER-1.0；需求基線仍為V5.3。
- 整合模型：27個實體、60條關聯；27筆實體說明與16組業務／一致性約束。
- 靜態核對：60個FK均有對應端點及關聯，外鍵可空性與基數相符，27實體皆連通；實體表名稱與總圖一致。
- Notion回讀：7張Mermaid圖碼逐一與預期相符；第七節之外內容逐字保持，FR=77、BR=38、NFR=14，未知區塊=0。
- Notion最後修改時間：2026-10-24T15:20:39.020Z。
- 驗證範圍為模型結構及Notion圖碼回讀；不代表資料庫已實作、Mermaid渲染器已做視覺驗收或業務測試已通過。
- 本地檔案：system-er-model.md、system-er-model.mmd；同步前後頁面及精確更新請求已另存供追溯。

