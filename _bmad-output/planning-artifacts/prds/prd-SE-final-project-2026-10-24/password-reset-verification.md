# FR-078 需求變更驗證

日期：2026-10-28（Asia/Taipei）。

- 來源核對：原 V5.3 與本地 PRD 未規劃忘記密碼，本次使用者授權新增。
- 差異審閱：password-reset-review.md；0 個未解決阻擋。結構及文字校訂各 0 建議。已補上新密碼不得與目前密碼相同，修正現行版本與數量標記。
- Notion 更新前靜態核對：{"frCount":78,"uniqueFr":78,"allIdsPresent":true,"existingFRUnchanged":true,"brSectionUnchanged":true,"totalDiagrams":7,"unchangedDiagrams":true,"entities":28,"relationships":61,"foreignKeys":61,"resetInAccount":true,"noBadUnicode":true}。
- FR 權威表為 78 項唯一編號 FR-001～078；既有 77 FR 列逐字保留。BR 權威節逐字保留，NFR 僅於 NFR-001 補充重設例外與登入撤銷。
- 整合 ER 圖新增 1 實體與 1 關聯，28 實體、61 關聯及 61 FK；帳號子系統同步，另外 5 張圖碼逐字保留。此為靜態結構驗證，未進行 Mermaid 視覺渲染、資料庫實作或軟體測試。
- Notion 發布：25 項精確更新已由工具確認成功（isError=false、無 warnings），原頁 ID 保持 3f901a2a-0574-80f4-8504-ecc138550a81；依工具指示不為無警告成功寫入額外回讀，不宣稱回讀驗證。
- 備份、預期結果與精確請求見 notion-before-password-reset-2026-10-28.md、notion-password-reset-preview-2026-10-28.md、notion-password-reset-update-2026-10-28.json。
