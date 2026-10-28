# PRD／SRS 新增需求同步差異審閱

日期：2026-10-28（Asia/Taipei）。範圍僅為本次同步diff與更新後SRS，對照srs-sync-inputs.md、FR-078／FORM-1.0／ER-1.1；不重審未變更的原始產品願景與77項需求。

## Overall verdict

新增需求已完整進入SRS的功能、分析與驗收層：FR-078有Story、功能列、完整規格、UC-07、狀態、循序圖與AT-13；FORM保留26群／119欄及九分類的建議狀態。原先六組ER的Owner、房碼、取消請求、調查與簽到關聯差異已校正，沒有發現critical／high或新增授權／時間例外。初審的1項medium字典欄名漂移已修正並窄範圍複核通過；最終無未解決critical／high／medium，無定稿阻擋。

## Decision-readiness — adequate

貳六明確區分既定與補訂；AT-14要求補訂值先確認再據以驗收。附錄待辦保留負責角色、實作前確認及尚未選定的限流／session／送達定義，沒有把所有新數值默認升格。

## Substance over theater — strong

補充內容直接對應開發缺口，並非新增裝飾性章節。密碼重設的目前Email、單次／30分鐘、重寄、Email切換互相撤銷、既有登入失效、錯誤密碼不消耗與停權不解除均有具體結果。

## Strategic coherence — adequate

仍保持網頁課程專案與四核心展示流程，沒有因文件更新重新起算三週、增加原生App、身分恢復子系統或新的自訂報名表。

## Done-ness clarity — strong

UC-07與AT-13涵蓋成功、到期等號、重用、重寄、相同舊密碼、不一致、Email競合與並發一次成功。完整FORM表與AT-14支援空值、上下限、條件必填及偽造欄位的驗證，且沒有宣稱已執行軟體測試。

## Scope honesty — strong

FORM欄位中的新增限制維持「建議」；ER與方法責任分配仍是邏輯提案、非DDL或框架承諾。調查明確不新增伺服器草稿流程，資料可關聯不擴張查看權。

## Downstream usability — adequate

三大章結構保留；完整表單、總ER＋六關聯投影、詳細字典與驗收引用具備。原有詳細字典保留了歷史、審核、期限、結果與通知深度，取消請求類別基數已改0..1。

### Findings

- **medium｜同一邏輯模型仍混用舊欄名**（參四「邏輯資料字典」，約2060～2169行）— 新ER-1.1與詳細字典對相同概念使用不同識別，且字典未標為別名。例如 `REGISTRATION.applied_at`對圖中的`registered_at`；取消申請`result / handled_by / handled_at`對`status / resolved_by / resolved_at`；`WAITLIST_OFFER.kind`對`offer_type`；`ANNOUNCEMENT.author_id`對`sender_id`；`NOTIFICATION.recipient_id / event_key`對`user_id / source_event_key`；`AUDIT_LOG.audit_id / operator`對`log_id / actor_id`。這不改變產品行為，但開發者會難以判斷是否要新增第二份欄位。*Fix:* 字典改採ER-1.1的主要欄名，原有業務說明保留；如刻意保留分析別名，列出對應並明說不是另一個儲存欄位。EVENT的`type`、`starts_at / ends_at`與`registration_starts_at / ends_at`亦可分別對齊總圖的`event_type`、`start_at / end_at`及`registration_start_at / registration_end_at`。

## Shape fit — adequate

採原課程SRS三大章、分析模型與附錄驗收結構合理；完整欄位嵌入貳六，讀者不必只靠外部附錄才能理解輸入規格。PRD仍保持摘要與完整FORM來源連結，沒有把119欄全塞進主PRD。

## 修正後窄範圍複核

主代理修正後重新讀取SRS詳細字典與ER-1.1來源，確認原medium已解決：

- REGISTRATION使用registered_at；取消申請使用status／resolved_by／resolved_at，且保留系統自動核准可空操作者說明。
- WAITLIST_OFFER使用offer_type；ANNOUNCEMENT使用sender_id；NOTIFICATION使用user_id／source_event_key；AUDIT_LOG使用log_id／actor_id，並明列target_id為邏輯參照。
- EVENT的event_type、start_at／end_at、registration_start_at／registration_end_at及registration_closed_early_at已對齊總圖，提前截止改為時間戳而非另一個布林來源。
- 移轉admin_id、CATEGORY.is_active、ROOM_CODE.assigned_at、ROOM_ACCESS.verified_at、TIME_POLL.deadline_at、POLL_DATE日期／範圍欄、FAVORITE複合鍵及邀請token_hash亦一致。

原finding保留為初審歷史，現已解決。業務說明、必要歷史與FORM建議狀態保留，未因欄名校正新增功能或升格建議值。最終gate：**通過，0項未解決阻擋**。

## Mechanical notes

- 版本／數量已改SRS1.1、78 FR／38 BR／14 NFR、FORM-1.0、ER-1.1。
- UC-07、時序圖3-7-6、AT-13～14與FR-078的交叉引用已出現，位置符合原文層級。
- 未發現新增範圍遺漏或既定時間／權限被改寫。
- 本審閱為文件語意差異審閱，未做應用程式測試、Mermaid視覺渲染或資料庫驗收。
