# 完整系統 ER Model

版本：ER-1.1，2026-10-28。依 Notion V5.4 與已確認 PRD 整合，涵蓋帳號、活動、報名／候補、時間調查、簽到／分享及治理資料。

這是供 SRS 與資料庫設計使用的邏輯模型提案，並非已建置的 Schema。圖中列出主要識別鍵、外鍵及少量關鍵屬性；其他業務欄位見實體表。28 個實體不代表必須拆成 28 張實體資料表，也不新增產品功能或改動既有權限與截止規則。

## 表示法與建模選擇

- PK：主鍵；FK：外鍵；UK：單欄唯一鍵。複合唯一、條件唯一、數量上限及跨表一致性另列約束，不以 UK 誤示每個欄位各自唯一。
- 關聯端點的 `||` 表示恰一個、`o|`／`|o` 表示零或一個、`o{`／`}o` 表示零至多個、`|{`／`}|` 表示一至多個。可空外鍵以欄位註解說明。
- `EVENT.owner_id` 是現任 Owner 的唯一資料來源；`EVENT.created_by` 永久保存原始主辦人。`EVENT_ORGANIZER` 僅記共同主辦及其指派／移除歷史，不再重複保存一份 Owner 角色。
- 私人活動與私人調查使用同一個 `ROOM_CODE`，採兩個可空目標外鍵加「恰一個有值」約束，避免把跨表 target_id 當成可直接驗證的外鍵。
- `WAITLIST_OFFER.registration_id` 可空，才能表示尚未報名會員收到人工加入邀請；接受後才連到依法建立的報名。
- 日期／時間依 Asia/Taipei 解讀；資料型別為示意，不先選 PostgreSQL 或 SQLite。符號及圖碼採 [Mermaid 官方 ER 語法](https://mermaid.js.org/syntax/entityRelationshipDiagram.html)。

## 整合總圖

```mermaid
erDiagram
    USER ||..o{ EMAIL_VERIFICATION : verifies
    USER ||..o{ PASSWORD_RESET : resets_password
    USER ||..o{ EVENT : creates
    USER ||..o{ EVENT : owns
    EVENT |o..o{ EVENT : repeats_from
    TIME_POLL |o..o{ EVENT : sources_drafts
    EVENT ||..o{ EVENT_ORGANIZER : has_coorganizers
    USER ||..o{ EVENT_ORGANIZER : is_coorganizer
    USER ||..o{ EVENT_ORGANIZER : assigns
    EVENT ||..o{ OWNERSHIP_TRANSFER : records
    USER ||..o{ OWNERSHIP_TRANSFER : previous_owner
    USER ||..o{ OWNERSHIP_TRANSFER : next_owner
    USER ||..o{ OWNERSHIP_TRANSFER : admin_operator

    EVENT ||--|{ EVENT_CATEGORY : classified_by
    CATEGORY ||--o{ EVENT_CATEGORY : labels
    EVENT |o..o{ ROOM_CODE : event_target
    TIME_POLL |o..o{ ROOM_CODE : poll_target
    ROOM_CODE ||..o{ ROOM_ACCESS : validated_as
    USER ||..o{ ROOM_ACCESS : validates

    EVENT ||..o{ INVITATION : restricts_access
    USER ||..o{ INVITATION : receives
    USER ||..o{ INVITATION : issues
    EVENT ||..o{ REGISTRATION : receives
    USER ||..o{ REGISTRATION : applies
    USER |o..o{ REGISTRATION : reviews
    INVITATION |o..o{ REGISTRATION : authorizes
    REGISTRATION ||..o| CANCELLATION_REQUEST : requests_cancellation
    USER |o..o{ CANCELLATION_REQUEST : resolves
    EVENT ||..o{ WAITLIST_OFFER : reserves_capacity
    USER ||..o{ WAITLIST_OFFER : receives
    USER |o..o{ WAITLIST_OFFER : manually_issues
    REGISTRATION |o..o{ WAITLIST_OFFER : links_application

    USER ||..o{ TIME_POLL : creates_poll
    TIME_POLL ||..|{ POLL_DATE : proposes
    POLL_DATE ||..|{ POLL_SLOT : divides_into
    TIME_POLL ||..o{ POLL_RESPONSE : receives
    USER ||..o{ POLL_RESPONSE : submits
    POLL_RESPONSE ||--o{ AVAILABILITY : selects
    POLL_SLOT ||--o{ AVAILABILITY : selected_in
    TIME_POLL ||..o{ POLL_INVITATION : restricts_access
    USER ||..o{ POLL_INVITATION : receives
    USER ||..o{ POLL_INVITATION : issues

    REGISTRATION ||..o| CHECK_IN : checked_in
    USER ||..o{ CHECK_IN : operates
    EVENT ||--o{ FAVORITE : saved_as
    USER ||--o{ FAVORITE : saves
    EVENT ||..o{ REVIEW : reviewed
    USER ||..o{ REVIEW : authors
    CHECK_IN ||..o{ REVIEW : qualifies
    USER |o..o{ REVIEW : deletes

    EVENT ||..o{ ANNOUNCEMENT : publishes
    USER ||..o{ ANNOUNCEMENT : sends
    USER ||..o{ NOTIFICATION : receives
    EVENT |o..o{ NOTIFICATION : relates_to
    ANNOUNCEMENT |o..o{ NOTIFICATION : dispatches
    USER ||..o{ REPORT : reports
    REPORT_REASON ||..o{ REPORT : categorizes
    EVENT |o..o{ REPORT : event_target
    REVIEW |o..o{ REPORT : review_target
    USER |o..o{ REPORT : handles
    USER |o..o{ AUDIT_LOG : actor

    USER {
        string user_id PK
        string email UK
        string password_hash
        string real_name
        string display_name
        string bio
        string gender
        date birth_date
        string city
        string platform_role
        string account_status
        datetime email_verified_at "nullable"
    }
    EMAIL_VERIFICATION {
        string verification_id PK
        string user_id FK
        string target_email
        string purpose
        string token_hash UK
        datetime expires_at
        datetime used_at "nullable"
    }
    PASSWORD_RESET {
        string reset_id PK
        string user_id FK
        string target_email
        string token_hash UK
        datetime issued_at
        datetime expires_at
        datetime used_at "nullable"
        datetime invalidated_at "nullable"
    }
    EVENT {
        string event_id PK
        string created_by FK
        string owner_id FK
        string source_event_id FK "nullable"
        string source_poll_id FK "nullable"
        string event_type
        string visibility
        string approval_mode
        string status
        int capacity "nullable for invitation-only"
        datetime registration_start_at
        datetime registration_end_at
        datetime start_at
        datetime end_at
        datetime published_at "nullable before publication"
        datetime registration_closed_early_at "nullable"
        string takedown_reason "nullable"
        int version "edit version, +1 per save"
    }
    EVENT_ORGANIZER {
        string organizer_id PK
        string event_id FK
        string user_id FK
        string assigned_by FK
        datetime assigned_at
        datetime removed_at "nullable"
    }
    OWNERSHIP_TRANSFER {
        string transfer_id PK
        string event_id FK
        string from_owner FK
        string to_owner FK
        string admin_id FK
        datetime transferred_at
    }
    CATEGORY {
        string category_id PK
        string name
        boolean is_active
    }
    EVENT_CATEGORY {
        string event_id PK, FK
        string category_id PK, FK
    }
    ROOM_CODE {
        string code PK
        string event_id FK "nullable; XOR poll_id"
        string poll_id FK "nullable; XOR event_id"
        datetime assigned_at
        datetime retired_at "nullable"
    }
    ROOM_ACCESS {
        string access_id PK
        string user_id FK
        string code FK
        datetime verified_at
    }
    INVITATION {
        string invitation_id PK
        string event_id FK
        string invitee_id FK
        string issued_by FK
        string token_hash UK
        string status
    }
    REGISTRATION {
        string registration_id PK
        string event_id FK
        string user_id FK
        string invitation_id FK "nullable"
        string reviewed_by FK "nullable for system action"
        string status
        datetime registered_at
        datetime closed_at "nullable"
    }
    CANCELLATION_REQUEST {
        string request_id PK
        string registration_id FK, UK
        string resolved_by FK "nullable for auto approval"
        string status
        datetime requested_at
        datetime deadline_at
        datetime resolved_at "nullable"
    }
    WAITLIST_OFFER {
        string offer_id PK
        string event_id FK
        string invitee_id FK
        string registration_id FK "nullable before manual acceptance"
        string issued_by FK "nullable for automatic offer"
        string offer_type
        string status
        datetime expires_at
    }
    TIME_POLL {
        string poll_id PK
        string creator_id FK
        string title
        string access_mode
        datetime opened_at
        datetime deadline_at
    }
    POLL_DATE {
        string poll_date_id PK
        string poll_id FK
        date candidate_date
        time range_start
        time range_end
    }
    POLL_SLOT {
        string slot_id PK
        string poll_date_id FK
        datetime slot_start
        datetime slot_end
    }
    POLL_RESPONSE {
        string response_id PK
        string poll_id FK
        string user_id FK
        datetime submitted_at
        datetime updated_at
    }
    AVAILABILITY {
        string response_id PK, FK
        string slot_id PK, FK
    }
    POLL_INVITATION {
        string invitation_id PK
        string poll_id FK
        string invitee_id FK
        string issued_by FK
        string token_hash UK
        string status
    }
    CHECK_IN {
        string checkin_id PK
        string registration_id FK, UK
        string operator_id FK
        string method
        datetime checked_at
    }
    FAVORITE {
        string user_id PK, FK
        string event_id PK, FK
        datetime created_at
    }
    REVIEW {
        string review_id PK
        string event_id FK
        string author_id FK
        string checkin_id FK
        string deleted_by FK "nullable"
        int rating
        string delete_source
        datetime deleted_at "nullable"
    }
    ANNOUNCEMENT {
        string announcement_id PK
        string event_id FK
        string sender_id FK
        string title
        string body
        datetime published_at
    }
    NOTIFICATION {
        string notification_id PK
        string user_id FK
        string event_id FK "nullable for account notice"
        string announcement_id FK "nullable for system notice"
        string source_event_key
        datetime created_at
        datetime read_at "nullable"
    }
    REPORT_REASON {
        string reason_id PK
        string title
        boolean is_active
    }
    REPORT {
        string report_id PK
        string reporter_id FK
        string reason_id FK
        string target_event_id FK "nullable; XOR target_review_id"
        string target_review_id FK "nullable; XOR target_event_id"
        string handled_by FK "nullable"
        string status
    }
    AUDIT_LOG {
        string log_id PK
        string actor_id FK "nullable for system action"
        string target_type
        string target_id "logical reference; not a polymorphic FK"
        string action
        datetime occurred_at
    }
```

## 實體與主要資料

| 分組 | 實體 | 用途與其他主要屬性 |
| --- | --- | --- |
| 帳號 | USER | 會員與Admin共用帳號；另含真實姓名、暱稱、自介、性別、生日、縣市。公開Profile是受限欄位投影，不另建組織帳號或主辦人專屬Profile。 |
| 帳號 | EMAIL_VERIFICATION | 註冊驗證／更換Email共用驗證紀錄；purpose區分用途，target_email保存待驗信箱，used_at與期限控制一次性使用。憑證只保存雜湊。 |
| 帳號 | PASSWORD_RESET | FR-078 的密碼重設紀錄；綁定帳號與目前已驗證 target_email，保存 issued_at、expires_at、used_at、invalidated_at；token_hash 唯一且不保存可用憑證。重設不更新 Email 驗證狀態。 |
| 活動 | EVENT | 另含名稱、介紹、地點、活動類型、報名／活動起迄、published_at、提前截止時間、取消／下架原因與時間、刪除標記。source_event_id、source_poll_id只記來源，不複製參與資格。QR由活動識別產生，不另建動態票券實體。 |
| 活動 | EVENT_ORGANIZER | 只記共同主辦；removed_at為空表示仍在任。原始主辦人不是額外現任角色。共同主辦接任時結束該共辦關係，並更新EVENT.owner_id。 |
| 活動 | OWNERSHIP_TRANSFER | 記錄原 Owner、新 Owner、Admin、時間與移轉依據，並可追溯候選人的同意。活動復開另記治理理由與前後狀態。 |
| 活動 | CATEGORY | 分類與啟用狀態；正式活動／社交揪團是EVENT的event_type，不是CATEGORY或不同流程。 |
| 活動 | EVENT_CATEGORY | 活動與分類的多對多關聯；一場活動1～3個不同分類。 |
| 存取 | ROOM_CODE | 六位數字字串及不可轉移的活動／調查歸屬。保留前導零；舊碼退役但不刪除重配，同一對象可保留多筆歷史碼。 |
| 存取 | ROOM_ACCESS | 會員驗證某房間碼的紀錄；對象由ROOM_CODE取得。紀錄存在不代表永久授權，仍須檢查目前碼、活動／調查狀態及既有報名資格。 |
| 存取 | INVITATION | 指定名單活動的帳號綁定存取邀請；另含發出、接受／拒絕、撤銷時間。與遞補／人工加入邀請分開，不占容量，也不自行套用12小時到期規則。 |
| 報名 | REGISTRATION | 每次申請一筆，可保留同人同活動多筆取消／拒絕歷史；另含審核時間與原因、關閉原因。invitation_id記錄本次申請使用的指定邀請。 |
| 報名 | CANCELLATION_REQUEST | 一筆報名最多一筆人工取消申請；同筆遭拒不得重提。deadline_at依既定最早期限算出，resolved_by為空可表示系統自動核准。 |
| 報名 | WAITLIST_OFFER | 自動遞補／人工加入邀請及其保留名額；另含發出、接受／拒絕／到期與結案時間。有效保留直接由本紀錄與期限判斷，不另建座位或票券。 |
| 調查 | TIME_POLL | 獨立調查，另含描述；opened_at記錄設定鎖定起點，不新增一套必須實作的調查草稿流程。 |
| 調查 | POLL_DATE | 同份調查的候選日期及該日時間範圍；可表達連續或不連續的1～5個日期。圖中的日期與時段實體不表示新增多種調查模式。 |
| 調查 | POLL_SLOT | 每格30分鐘的可選時段；隸屬一候選日期，開放後不可更動日期／時段設定。 |
| 調查 | POLL_RESPONSE | 一位會員在一份調查的回覆；建立者也可有自己的回覆，截止前更新同一份回覆。 |
| 調查 | AVAILABILITY | 回覆所勾選的時段，多對多關聯；未勾選的格不必逐格新增false資料。統計由選擇紀錄彙總，不另存每人可讀的公開投票表。 |
| 調查 | POLL_INVITATION | 私密指定帳號調查的存取邀請；與活動INVITATION分開，避免接受活動邀請就取得調查存取權。 |
| 參與 | CHECK_IN | 已核准報名的簽到，method區分QR／人工；operator_id是操作人，參與者由REGISTRATION.user_id取得，不把主辦人手動操作誤當主辦人出席。 |
| 參與 | FAVORITE | 會員收藏活動的關聯；複合主鍵避免重複收藏，仍須依目前活動存取資格顯示。 |
| 社群 | REVIEW | 另含評論文字、建立／修改時間與管理刪除原因。checkin_id是發文資格來源；author_id與event_id必須和該簽到所屬報名一致。 |
| 通知 | ANNOUNCEMENT | 活動公告的內容與發送人；不把每位收件人的已讀狀態存到同一公告欄位。 |
| 通知 | NOTIFICATION | 每位收件人一筆，另含標題及依資格裁切後的內容；公告通知可連ANNOUNCEMENT，系統通知可不連公告。read_at記個人已讀，送達定義仍按驗收待辦補訂。 |
| 治理 | REPORT_REASON | Admin維護的檢舉原因選項；停用不破壞既有檢舉關聯。 |
| 治理 | REPORT | 活動／評論檢舉共用案件；另含說明、提出／處理時間及處理結果。handled_by記最近處理者，處理歷史由AUDIT_LOG保留。 |
| 治理 | AUDIT_LOG | 重要管理／系統處置的稽核；另含必要的前後狀態及經過濾的摘要。target_type與target_id是可追溯的邏輯對象識別，不標成可跨不同表驗證的FK，也不記錄可使用的驗證憑證或完整私密個資。 |

## 關聯之外必須維護的約束

1. **會員與Email。** USER.email唯一；Email驗證與帳號停權分開。更換Email先保存於EMAIL_VERIFICATION.target_email，驗證成功且再次通過唯一性檢查後才替換USER.email；維持同一user_id。驗證30分鐘、單次使用，完成驗證不解除停權。公開Profile不得直接回傳整列USER。
2. **主辦團隊。** 每場恰一位現任Owner與至多四位在任共辦；有效共辦關係不得重複，同人不能同時為該場Owner及共辦。原始主辦人歷史不占額外團隊名額；共同主辦接任不因此取得額外Owner專屬權。這些限制不能只靠crow's-foot的「多」表達。
3. **角色互斥。** 任命前排除PENDING／WAITLISTED／APPROVED、已簽到或有效遞補／人工加入邀請者；僅取消／拒絕歷史不阻擋。任命不自動取消任何參與資格；任命、報名與接受加入邀請並行時，必須共同維持互斥。
4. **分類。** EVENT_CATEGORY的(event_id, category_id)不得重複，一場活動1～3個分類；搜尋多選採OR並去重。選項停用不能讓既有關聯失去可追溯的意義。
5. **全域房間碼。** ROOM_CODE的event_id與poll_id恰一個有值；code全歷史唯一、不可改配對象、不可回收，退役後不得重新啟用。同一私人對象目前至多一個未退役碼，發布／開放所需的碼必須存在，驗碼仍檢查該對象的存取模式。換碼使舊碼退役，原PENDING／WAITLISTED／APPROVED免重驗，其他人須用新碼；再辦一次不能沿用原碼。刪草稿也不得釋出其已配置碼，採軟刪或保留歸屬歷史由實作設計決定。
6. **報名歷史與邀請來源。** 同會員同活動可有多筆歷史，但不能重複有效報名；不可對所有歷史加無條件(event_id, user_id)唯一限制。指定名單申請需已接受的有效INVITATION，且活動及受邀帳號相符；撤邀按既定期限終止對應有效報名。發邀、換碼及其他專屬操作仍檢查現任角色與接任限制。
7. **候補與保留名額。** APPROVED人數＋有效PENDING加入邀請保留名額不得超容量；同一(event_id, invitee_id)至多一個有效加入邀請，不得讓已核准者再占一個保留。WAITLIST_OFFER有報名時，其event_id、invitee_id必須與該報名一致；尚未報名的人工加入邀請可先無registration_id，接受成功時才建立並連結報名。一般報名／接受加入均不得讓主辦團隊同時成為參與者。自動／人工期限依既定規則計算，不新增共用TTL；指定名單活動不建立候補／加入保留。
8. **候補退出與取消申請。** 候補拒絕／邀請到期須結案、退出並釋放保留一次；重報用新REGISTRATION與新時間，不復活原順位。CANCELLATION_REQUEST最多一筆對應一筆報名，最晚期限依申請加12小時、活動日00:00、簽到開始取最早；同筆被拒不得再提。
9. **截止與歷史。** REGISTRATION.closed_at等欄位示意如何區分已關閉的待處理資料；FR-076具體終態碼仍交資料模型設計，不以本圖新增業務狀態。即使排程未處理，後端仍須以當下時間拒絕逾期接受／核准。原始報名時間不可被審核時間取代；同時戳次排序由小組補訂。
10. **簽到與分享。** 每報名至多一筆CHECK_IN，且跨報名歷史仍須維持同活動同會員一次簽到。REVIEW須符合活動結束、已核准且本人成功簽到；其活動、作者與簽到所屬報名一致。每人每活動至多一篇有效貼文，自刪可新增歷史列再發，Admin刪除紀錄會阻擋重發；不得以全歷史唯一限制誤禁自刪重發。
11. **調查。** 每調查1～5個不同候選日期，每格30分鐘；(poll_id, candidate_date)、(poll_date_id, slot_start)、(poll_id, user_id)各自唯一。AVAILABILITY的回覆與時段須屬同一調查。本人只讀本人選擇；管理者／Admin僅另讀統計與參與名單，不能因ER可連接USER就讀他人的個別時段。建立者可作一般回覆者，截止前更新，截止後鎖定。
12. **來源與複製。** TIME_POLL可產生零至多個EVENT，EVENT.source_poll_id可空；再辦的EVENT.source_event_id可空且不可指向自己。來源關聯不代表複製報名、簽到、評論、房碼驗證或邀請接受結果，也不授予調查結果查看權；新邀請需各自的新紀錄與連結。
13. **公告與通知。** 每次成功事件以source_event_key識別，(source_event_key, user_id)唯一以防重送；同一公告可有多位收件者，單一通知最多連一個公告。收件資格按發送當下角色及三種有效報名狀態決定；報名者內容不含Owner停權細節。通知FK不是存取權憑證。
14. **檢舉。** REPORT.target_event_id與target_review_id恰一個有值；不能同時把評論及其所屬活動當成兩個檢舉目標。回報者只能檢舉有權查看的內容，Admin處理與原因維護仍依平台角色驗證；狀態名稱與保留期間不在本圖擅自定案。
15. **停權、移轉與復開。** Owner 停權前先下架其全部未結束活動。FR-073 移轉時，EVENT.owner_id、接任者原共辦關係（如有）、OWNERSHIP_TRANSFER 與稽核須一致。FR-079 復開另行驗證與留痕，使用當下 Owner 並沿用原時間、提前截止及報名／候補／邀請期限。
16. **資料保留及安全。** 已發布活動、報名、邀請、簽到、管理刪文與重要治理歷史不得靠物理刪除繞過規則。房間碼、檢舉、稽核等資料保留／軟刪方式仍須符合後續架構及保留政策；不套用90天自動清除。本圖表示可關聯，不表示所有角色可讀取全部欄位。

17. **密碼重設。** PASSWORD_RESET.user_id 對應同一 USER，target_email 須為發出及使用時的目前已驗證 Email；僅 token_hash 唯一，不將 user_id 設為唯一而抹掉歷史。30 分鐘到期且一次性；重寄撤銷先前未用連結。成功更新密碼、消耗憑證、撤銷其他重設及待完成 Email 變更憑證、失效所有既有登入須一致完成；Email 正式切換亦撤銷重設憑證，與並發重設互斥檢查。重設不解除停權、不更改 user_id 或活動關係；成功通知寄送失敗不回復密碼。

## 模型範圍與後續設計

現行需求共 79 項 FR。此概念模型記錄 FR-073 與 FR-079 所需的治理資料，提名、同意與分開稽核的儲存方式由後續實作設計決定。熱度統計、候補順位顯示、有效名額、公開 Profile 及靜態 QR 可由既有資料與規則產生。登入 session、排程、SMTP／通知投遞佇列、索引與交易鎖屬實作設計。

在實作前仍須決定：外鍵／刪除策略、條件唯一的資料庫實現、房間碼歷史保留方式、FR-076終態編碼、報名同時戳排序，以及稽核邏輯對象的保存方式。這些由架構與資料模型設計者承接；產品行為、權限與期限維持現行PRD。
