# JoinPal 六張關聯投影 Mermaid erDiagram 語法

每個區塊可獨立貼入支援 Mermaid erDiagram 的編輯器。六張投影保留原圖的 61 個不重複關聯，跨圖共出現 68 次。

本版使用 Mermaid 原生烏鴉腳記法，主鍵列於實體框內，以 PK 標示；同一實體的多個 PK 欄位共同構成複合主鍵。欄位僅列原圖中的主鍵，識別欄位以 string 表達；完整欄位及實際資料庫型別仍見資料字典與 schema.sql。

基數：|| 為恰一筆；左端 |o／右端 o| 為零或一筆；左端 }o／右端 o{ 為零至多筆；左端 }|／右端 |{ 為一至多筆。

連線中的 -- 為識別關聯，.. 為非識別關聯。本版依既有 schema 的主鍵與外鍵判定：被參照實體的鍵透過外鍵構成子實體複合主鍵時使用實線，其餘使用虛線。實線／虛線不表示該關聯是否必填，必填與否由端點基數表示。

如需橫向排版，可將 direction TB 改為 direction LR。

語法參考：[Mermaid ER diagram 官方文件](https://mermaid.js.org/syntax/entityRelationshipDiagram.html)。

## 圖 3 11 帳號與主辦權關聯投影

```mermaid
erDiagram
    direction TB

    EMAIL_VERIFICATION {
        string verification_id PK
    }

    EVENT {
        string event_id PK
    }

    EVENT_ORGANIZER {
        string organizer_id PK
    }

    OWNERSHIP_TRANSFER {
        string transfer_id PK
    }

    PASSWORD_RESET {
        string reset_id PK
    }

    USER {
        string user_id PK
    }

    USER ||..o{ EMAIL_VERIFICATION : verifies
    USER ||..o{ PASSWORD_RESET : resets_password
    USER ||..o{ EVENT : creates
    USER ||..o{ EVENT : owns
    EVENT ||..o{ EVENT_ORGANIZER : has_coorganizers
    USER ||..o{ EVENT_ORGANIZER : is_coorganizer
    USER ||..o{ EVENT_ORGANIZER : assigns
    EVENT ||..o{ OWNERSHIP_TRANSFER : records
    USER ||..o{ OWNERSHIP_TRANSFER : previous_owner
    USER ||..o{ OWNERSHIP_TRANSFER : next_owner
    USER ||..o{ OWNERSHIP_TRANSFER : admin_operator
```

EVENT.owner_id是唯一現任Owner來源；EVENT_ORGANIZER只記共辦指派／移除歷史，每場最多4位在任共辦。EMAIL_VERIFICATION與PASSWORD_RESET分開用途，重設不改停權與Email驗證狀態。

## 圖 3 12 活動分類與私人存取關聯投影

```mermaid
erDiagram
    direction TB

    CATEGORY {
        string category_id PK
    }

    EVENT {
        string event_id PK
    }

    EVENT_CATEGORY {
        string event_id PK, FK "複合主鍵的一部分"
        string category_id PK, FK "複合主鍵的一部分"
    }

    ROOM_ACCESS {
        string access_id PK
    }

    ROOM_CODE {
        string code PK
    }

    TIME_POLL {
        string poll_id PK
    }

    USER {
        string user_id PK
    }

    USER ||..o{ EVENT : creates
    USER ||..o{ EVENT : owns
    EVENT |o..o{ EVENT : repeats_from
    TIME_POLL |o..o{ EVENT : sources_drafts
    EVENT ||--o{ EVENT_CATEGORY : classified_by
    CATEGORY ||--o{ EVENT_CATEGORY : labels
    EVENT |o..o{ ROOM_CODE : event_target
    TIME_POLL |o..o{ ROOM_CODE : poll_target
    ROOM_CODE ||..o{ ROOM_ACCESS : validated_as
    USER ||..o{ ROOM_ACCESS : validates
```

ROOM_CODE以六位字串為鍵，event_id與poll_id恰一有值；同一對象可保留歷史多碼但至多一個目前有效碼，所有碼不移轉或回收。ROOM_ACCESS紀錄不是永久授權，EVENT_CATEGORY於發布時1～3項、草稿可0項的限制另由業務檢查。 repeats_from 為 EVENT 的自我關聯：每個重辦活動最多對應一個原活動，一個原活動可衍生多個重辦活動。

## 圖 3 13 報名取消與邀請關聯投影

```mermaid
erDiagram
    direction TB

    CANCELLATION_REQUEST {
        string request_id PK
    }

    EVENT {
        string event_id PK
    }

    INVITATION {
        string invitation_id PK
    }

    REGISTRATION {
        string registration_id PK
    }

    USER {
        string user_id PK
    }

    WAITLIST_OFFER {
        string offer_id PK
    }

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
```

每筆報名最多一筆取消申請；人工加入可暫無registration_id，但邀請始終綁定活動及本人。指定名單INVITATION與保留席位的WAITLIST_OFFER分開，不混用到期規則。

## 圖 3 14 獨立時間調查關聯投影

```mermaid
erDiagram
    direction TB

    AVAILABILITY {
        string response_id PK, FK "複合主鍵的一部分"
        string slot_id PK, FK "複合主鍵的一部分"
    }

    EVENT {
        string event_id PK
    }

    POLL_DATE {
        string poll_date_id PK
    }

    POLL_INVITATION {
        string invitation_id PK
    }

    POLL_RESPONSE {
        string response_id PK
    }

    POLL_SLOT {
        string slot_id PK
    }

    TIME_POLL {
        string poll_id PK
    }

    USER {
        string user_id PK
    }

    TIME_POLL |o..o{ EVENT : sources_drafts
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
```

POLL_DATE→POLL_SLOT表達可選格點；POLL_RESPONSE表示會員提交，AVAILABILITY連到所勾格點。依FORM空集合建議可保留已回覆但0格的紀錄，不新增調查草稿流程。建立者與Admin只讀統計及參與名單，個人選擇只本人可見。

## 圖 3 15 簽到收藏與評論關聯投影

```mermaid
erDiagram
    direction TB

    CHECK_IN {
        string checkin_id PK
    }

    EVENT {
        string event_id PK
    }

    FAVORITE {
        string user_id PK, FK "複合主鍵的一部分"
        string event_id PK, FK "複合主鍵的一部分"
    }

    REGISTRATION {
        string registration_id PK
    }

    REVIEW {
        string review_id PK
    }

    USER {
        string user_id PK
    }

    EVENT ||..o{ REGISTRATION : receives
    USER ||..o{ REGISTRATION : applies
    REGISTRATION ||..o| CHECK_IN : checked_in
    USER ||..o{ CHECK_IN : operates
    EVENT ||--o{ FAVORITE : saved_as
    USER ||--o{ FAVORITE : saves
    EVENT ||..o{ REVIEW : reviewed
    USER ||..o{ REVIEW : authors
    CHECK_IN ||..o{ REVIEW : qualifies
    USER |o..o{ REVIEW : deletes
```

CHECK_IN連到已核准REGISTRATION，operator_id是操作人，參與者由報名取得；每報名至多一筆，跨歷史仍維持同會員同活動一次。REVIEW連到簽到，作者／活動須與原報名一致，管理刪文後禁止再發。

## 圖 3 16 通知治理與稽核關聯投影

```mermaid
erDiagram
    direction TB

    ANNOUNCEMENT {
        string announcement_id PK
    }

    AUDIT_LOG {
        string log_id PK
    }

    EVENT {
        string event_id PK
    }

    NOTIFICATION {
        string notification_id PK
    }

    REPORT {
        string report_id PK
    }

    REPORT_REASON {
        string reason_id PK
    }

    REVIEW {
        string review_id PK
    }

    USER {
        string user_id PK
    }

    EVENT ||..o{ REVIEW : reviewed
    USER ||..o{ REVIEW : authors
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
```

NOTIFICATION依收件人及來源事件去重，可無公告來源。REPORT只指向活動或評論其中之一；AUDIT_LOG.target_id為邏輯參照，並非跨表FK。狀態／原因初始選項見FORM建議，保留期限仍交實作設計。
