# v0.3 核對與交付紀錄

日期：2026-10-28。

## v0.2 實際核對

核對對象為 `prototype-v0.2.zip` 與更新前的 `mockups/app.js`、`account-admin.js`。兩個來源檔的SHA-256皆與v0.2 ZIP內容一致，避免把後來修改的工作檔誤當成舊版證據。

| 使用者詢問 | v0.2狀況 | 程式證據 |
| --- | --- | --- |
| 建立調查 FR-043 | **未展示建立流程**；只提供固定範例的本人填寫、統計、截止後建活動 | `pollDates`固定三天、`slots`固定四格、`pollClosed`固定截止；`poll()`說明建立／設定修改列於規格，沒有建立表單或入口 |
| 分享討論 | **已有基本流程**：核准、簽到、結束後1～5星／300字心得，發布至公開討論板 | `reviewComposer`、`review-form`、`board`、`reviewsFor`；具有自刪及管理刪除限制，但無本人編輯，且入口位於活動詳情，不便直接找到 |

## v0.3 補齊

新增 [poll-sharing.js](mockups/poll-sharing.js)，接入同一離線原型：

- 時間調查清單、建立草稿、1～5個不重複日期、每日30分鐘範圍、截止、Public／私人碼／指定帳號、確認並開放。
- 開放後只改主題／描述；本人回覆按調查及帳號隔離，建立者／Admin看各格統計熱度與分開名單，不提供姓名與格的對照。
- 私人碼與活動共用本地配置範圍，退役碼不重配；有效受邀本人接受後才能填寫。
- 明確的「模擬到達調查截止」工具；截止後停止填寫，僅建立者自行選時間建立新活動草稿，不將回覆轉報名。
- 分享討論的合格活動入口、演練情境、分活動星等／文字、公開預覽、發布、本人編輯／取消編輯／自刪歷史／重發；管理刪除後仍禁止重發。
- 原帳號與Admin流程繼續保留；舊版ZIP、PRD與SRS不修改。UI視覺仍為暫定草案。

## 已執行檢查

原流程13組＋帳號／Admin21組＋調查／分享22組，共**56組不同模型檢查通過**。後兩份檢查都會先執行共同13組，計總數時未重複加算。另檢查三份JavaScript語法、HTML資產與Markdown連結、六UJ及77FR參照。

```powershell
node _bmad-output/planning-artifacts/ux-designs/ux-SE-final-project-2026-10-25/.working/check-artifacts.cjs
node _bmad-output/planning-artifacts/ux-designs/ux-SE-final-project-2026-10-25/.working/check-account-admin.cjs
node _bmad-output/planning-artifacts/ux-designs/ux-SE-final-project-2026-10-25/.working/check-poll-sharing.cjs
```

本輪使用Node VM與DOM替身執行原型的實際狀態邏輯，並非真實瀏覽器點擊／排版測試。觸控拖曳、鍵盤與輔助技術的真實裝置驗證仍待執行，不以模型檢查聲稱已通過。

## 獨立審查及修正

完成一輪獨立程式審查，確認並修正8項：非預設調查刷新後誤載預設選格、點選時段後時間標籤消失、星等跨活動共用、從調查取代草稿時舊私人碼未退役、統計欠熱度色階、自刪未留歷史、後期建立調查無法試走截止、觸控拖曳政策與取消處理不足。每項皆加入模型／靜態檢查或對應流程檢查；真實觸控手勢仍保留未驗證界線。

本輪沒有未處理的審查發現。這是設計原型的覆蓋與檢查，不是全77項正式功能、後端授權、寄信或併發驗收。依先前使用者選擇，本輪不執行Git暫存或提交。
