# SRS 同步差異萃取（2026-10-28）

範圍：現有SRS對照PRD、password-reset-spec.md、FORM-1.0、ER-1.1與最新memlog；僅盤點本次新增內容及其必要一致性。未改SRS原文，未重新取得遠端Notion。

## 結論

SRS仍為2026-10-24的1.0版，全文尚無FR-078、忘記密碼或FORM-1.0；正文與來源表仍稱77項FR。需同步為78 FR、38 BR、14 NFR的V5.5需求參照，並保持FORM新數值是「本次補訂建議基線」，不能視為已經使用者採納的正式新規則。

## 必須同步的位置

| 現有位置 | 缺漏／舊內容 | 建議最小同步 |
| --- | --- | --- |
| 封面版本、壹前言、壹四展示基線、附錄來源與文件末尾 | 1.0／2026-10-24、FR-001～077、77 Must，來源表只有10/24 PRD與六組舊ER | 更新SRS編修版本與日期，引用PRD現行V5.5、FORM-1.0、ER-1.1；保留原展示日期推估，不重新起算三週。 |
| 壹三內外部邊界 | 帳號／寄信只有註冊、Email變更 | 加入忘記密碼的申請／重設與寄信成功通知；活動事件仍站內通知，勿誤增一般活動Email。 |
| 貳一 Epic1.0、貳二功能清單、貳三帳號功能說明 | FR-001～005，沒有重設 | 加一則帳號恢復Story（可用1.4）、FR-078 Must表列與完整規則；其它77項原編號不改。 |
| 貳四資料修改補充、貳五NFR-001 | 新舊Email切換未提重設鏈；未登入／停權禁止操作容易覆蓋重設例外 | 重設綁目前已驗證Email，30分鐘單次；重寄撤銷先前鏈、成功撤銷登入與待完成Email變更鏈；Email正式切換撤銷重設鏈。停權可重設但不解除停權、不自動登入、不改會員及活動關係。NFR-001需明列受限密碼重設例外。 |
| 貳需求規格與欄位索引 | 無完整表單格式，沒有九分類選項實表 | 可在貳新增「六、表單欄位與驗證」，完整納入FORM-1.0的G01～G10、F01～F26與選項表，或明確連結唯一完整表；SRS作獨立開發文件時宜保留表內容。保持119欄、九分類、六檢舉原因及來源狀態。 |
| 參一帳號使用案例圖 | 沒有忘記密碼，需求對應只FR001～005 | 補申請與重設案例，Guest／會員可啟動，寄信服務可作支援外部Actor；不將有效會員當忘記密碼前置。 |
| 參二核心UC | UC-01～06無重設 | 新增UC-07：申請→一致訊息→合格Email信件→新／確認密碼→驗證憑證→一致完成→通知→正常登入；含到期、重複、舊密碼相同、無效Email、並發與停權分支。 |
| 參三狀態、參六循序圖 | 缺PASSWORD_RESET生命周期與處理責任 | 增有效未用→已用／過期／撤銷的邏輯結果，非新帳號狀態；加重設申請與提交時序，成功更新／撤銷一次完成，郵件成功通知失敗不回復密碼。 |
| 附錄AT矩陣 | AT-01～12無重設或全欄位邊界測試 | 新增AT-13忘記密碼與AT-14表單欄位：含30分鐘等號、單次、重寄、換Email競合、舊session失效與狀態不洩露；空值／剛好界線／超限／條件必填／非法選項／集合去重。未採納補訂值需確認後才能據以驗收。 |
| 附錄待確認與字典文字 | 九分類、案件狀態、公告字數等一律寫待設計 | 改為已有FORM建議值可供確認，保留責任角色與補訂時點；寄送／重試限流、session撤銷機制、送達／已讀與部署參數仍未定。 |

## ER-1.1與現有SRS模型的直接差異

| 現有SRS | ER-1.1應對齊的內容 |
| --- | --- |
| EVENT_ORGANIZER含role，文字要求EVENT.owner與團隊Owner角色一致 | EVENT.owner_id是唯一現任Owner來源；EVENT_ORGANIZER只記共辦與移除歷史，不再留重複Owner角色。每場Owner＋共辦≤5仍需獨立業務約束。 |
| 未獨立表示EMAIL_VERIFICATION，USER內pending_email／verification_record作概念屬性 | 分離EMAIL_VERIFICATION（註冊／換Email purpose），保存target_email、token_hash、期限及used_at；新增PASSWORD_RESET專用實體與USER一對零至多。不能只在USER放明文token或一個reset欄。 |
| ROOM_CODE_ALLOCATION泛型target_kind／target_id；TIME_POLL至多一筆配置 | 改用ROOM_CODE.code PK；event_id與poll_id為真實可空FK且XOR；允許歷史多碼、目前至多一個有效碼，不能把跨表target_id冒充FK。ROOM_ACCESS連到code。 |
| REGISTRATION至CANCELLATION_REQUEST的ER與類別圖均0..* | 最新模型為一筆報名最多一筆人工取消申請；registration_id FK＋UK，與拒絕後不可重提一致。類別圖也需改為0..1。 |
| POLL_DATE直接連AVAILABILITY，字典為user/date/selected_slots | 增POLL_SLOT與POLL_RESPONSE；AVAILABILITY以response_id＋slot_id複合鍵，回覆／時段屬同一調查。一位會員一份目前回覆，空回覆與最多240格是FORM本次建議。 |
| CHECK_IN僅直接USER／EVENT，REVIEW沒有簽到FK | CHECK_IN以registration_id FK＋UK綁核准報名，operator_id與出席者分開；REVIEW.checkin_id作資格來源，作者／活動須與簽到報名一致。同會員同活動唯一跨歷史檢查保留。 |
| INVITATION／POLL_INVITATION與REPORT以泛型target_id作PK／FK簡寫 | 活動／調查邀請使用各自目標FK；REPORT.target_event_id與target_review_id可空XOR；AUDIT_LOG的target_type／target_id才保留明確標示的邏輯參照，不聲稱可跨表FK。 |
| 六組ERD無完整整合圖／字段 | 宜補28實體61關聯總圖與ER-1.1完整字典，六組圖如保留應從同一模型投影；不可保留互相矛盾的舊關聯而僅新增PASSWORD_RESET。 |

## 可保留的SRS字典深度

SRS現有字典仍有需求層資料意義可保留：EVENT完整起迄／報名期間／提前截止及下架歷史、REGISTRATION原始排序時間／理由／FR-076待定終態、CANCELLATION_REQUEST最早deadline、WAITLIST_OFFER種類／期限／保留與結案、INVITATION綁定與再辦重建、CHECK_IN方法及操作人、REVIEW刪除來源、NOTIFICATION個人已讀／事件去重、ANNOUNCEMENT送達紀錄、REPORT說明與處理結果、AUDIT_LOG過濾個資的要求。

上述意義不需全刪。可按ER-1.1改名與拆分後留在欄位表，或由完整實體字典＋跨表約束承接。要清楚區分：業務語意可保留，舊示意欄位不必維持為物理欄位。也要保留「邏輯模型非DDL、未選SQL型別／索引／鎖、未擴大資料讀取權」界線。

## 不應擅自增加的內容

- 不升格FORM本次建議的15～64密碼、9,999容量、文字上限、九分類等為使用者已採納；既定／補訂逐列保留。
- 不新增FR-079或新的會員恢復方式、調查草稿子系統、圖檔上傳、自訂報名問項。
- 不改原Owner接任權限、候補截止、QR窗口、四核心展示流程與既有私密資料存取範圍。
- 本次文件核對不是應用程式、資料庫或圖形渲染驗收，不宣稱測試通過。
