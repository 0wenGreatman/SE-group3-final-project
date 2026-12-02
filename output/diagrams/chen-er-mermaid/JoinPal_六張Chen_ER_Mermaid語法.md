# JoinPal 六張 Chen ER 關聯投影的 Mermaid 語法

本檔對應 Word 文件第 54–59 頁的六張圖。每個 Mermaid 區塊可獨立貼入支援 Mermaid 的編輯器。

Mermaid 的 erDiagram 採烏鴉腳記法；本檔以 flowchart 模擬 Chen 表示法。矩形代表實體、菱形代表關聯，膠囊形節點近似橢圓屬性，主鍵文字加底線。屬性僅列主鍵，完整欄位仍見文件資料字典。自動排版不會與 Word 的手動座標完全一致。

基數沿用原圖：1 為一筆、0..1 為零或一筆、0..N 為零至多筆、1..N 為一至多筆。實體與菱形之間線段上的基數，表示另一端一筆可對應該實體的筆數。複合主鍵的各欄位共同構成主鍵，不表示每個欄位單獨唯一。

若編輯器沒有顯示主鍵底線，可將主鍵節點標籤加上 PK 字樣。圖面配置可將 flowchart LR 改為 flowchart TB。

語法參考：[Mermaid flowchart](https://mermaid.js.org/syntax/flowchart.html)、[Mermaid ER diagram](https://mermaid.js.org/syntax/entityRelationshipDiagram.html)。

## 圖 3 11 帳號與主辦權關聯投影

```mermaid
flowchart LR
    %% 矩形＝實體；菱形＝關聯；膠囊形＝主鍵屬性
    %% 線段上的基數沿用原圖的實體端讀法

    EMAIL_VERIFICATION["EMAIL_VERIFICATION"]
    EVENT["EVENT"]
    EVENT_ORGANIZER["EVENT_ORGANIZER"]
    OWNERSHIP_TRANSFER["OWNERSHIP_TRANSFER"]
    PASSWORD_RESET["PASSWORD_RESET"]
    USER["USER"]

    %% 主鍵屬性；同一實體若有兩個主鍵欄位，兩者共同組成主鍵
    EMAIL_VERIFICATION --- PK_EMAIL_VERIFICATION_verification_id(["verification_id"]):::pk
    EVENT --- PK_EVENT_event_id(["event_id"]):::pk
    EVENT_ORGANIZER --- PK_EVENT_ORGANIZER_organizer_id(["organizer_id"]):::pk
    OWNERSHIP_TRANSFER --- PK_OWNERSHIP_TRANSFER_transfer_id(["transfer_id"]):::pk
    PASSWORD_RESET --- PK_PASSWORD_RESET_reset_id(["reset_id"]):::pk
    USER --- PK_USER_user_id(["user_id"]):::pk

    %% 關聯與基數
    USER ---|"1"| R01{"verifies"} ---|"0..N"| EMAIL_VERIFICATION
    USER ---|"1"| R02{"resets_password"} ---|"0..N"| PASSWORD_RESET
    USER ---|"1"| R03{"creates"} ---|"0..N"| EVENT
    USER ---|"1"| R04{"owns"} ---|"0..N"| EVENT
    EVENT ---|"1"| R05{"has_coorganizers"} ---|"0..N"| EVENT_ORGANIZER
    USER ---|"1"| R06{"is_coorganizer"} ---|"0..N"| EVENT_ORGANIZER
    USER ---|"1"| R07{"assigns"} ---|"0..N"| EVENT_ORGANIZER
    EVENT ---|"1"| R08{"records"} ---|"0..N"| OWNERSHIP_TRANSFER
    USER ---|"1"| R09{"previous_owner"} ---|"0..N"| OWNERSHIP_TRANSFER
    USER ---|"1"| R10{"next_owner"} ---|"0..N"| OWNERSHIP_TRANSFER
    USER ---|"1"| R11{"admin_operator"} ---|"0..N"| OWNERSHIP_TRANSFER

    classDef default fill:#ffffff,stroke:#333333,color:#111111;
    classDef entity fill:#f3f3f3,stroke:#333333,color:#111111;
    classDef pk fill:#ffffff,stroke:#333333,color:#111111,text-decoration:underline;
    class EMAIL_VERIFICATION,EVENT,EVENT_ORGANIZER,OWNERSHIP_TRANSFER,PASSWORD_RESET,USER entity;
```

EVENT.owner_id是唯一現任Owner來源；EVENT_ORGANIZER只記共辦指派／移除歷史，每場最多4位在任共辦。EMAIL_VERIFICATION與PASSWORD_RESET分開用途，重設不改停權與Email驗證狀態。

## 圖 3 12 活動分類與私人存取關聯投影

```mermaid
flowchart LR
    %% 矩形＝實體；菱形＝關聯；膠囊形＝主鍵屬性
    %% 線段上的基數沿用原圖的實體端讀法

    CATEGORY["CATEGORY"]
    EVENT["EVENT"]
    EVENT_CATEGORY["EVENT_CATEGORY"]
    ROOM_ACCESS["ROOM_ACCESS"]
    ROOM_CODE["ROOM_CODE"]
    TIME_POLL["TIME_POLL"]
    USER["USER"]

    %% 主鍵屬性；同一實體若有兩個主鍵欄位，兩者共同組成主鍵
    CATEGORY --- PK_CATEGORY_category_id(["category_id"]):::pk
    EVENT --- PK_EVENT_event_id(["event_id"]):::pk
    EVENT_CATEGORY --- PK_EVENT_CATEGORY_event_id(["event_id"]):::pk
    EVENT_CATEGORY --- PK_EVENT_CATEGORY_category_id(["category_id"]):::pk
    ROOM_ACCESS --- PK_ROOM_ACCESS_access_id(["access_id"]):::pk
    ROOM_CODE --- PK_ROOM_CODE_code(["code"]):::pk
    TIME_POLL --- PK_TIME_POLL_poll_id(["poll_id"]):::pk
    USER --- PK_USER_user_id(["user_id"]):::pk

    %% 關聯與基數
    USER ---|"1"| R01{"creates"} ---|"0..N"| EVENT
    USER ---|"1"| R02{"owns"} ---|"0..N"| EVENT
    EVENT ---|"原活動 0..1"| R03{"repeats_from"} ---|"重辦活動 0..N"| EVENT
    TIME_POLL ---|"0..1"| R04{"sources_drafts"} ---|"0..N"| EVENT
    EVENT ---|"1"| R05{"classified_by"} ---|"0..N"| EVENT_CATEGORY
    CATEGORY ---|"1"| R06{"labels"} ---|"0..N"| EVENT_CATEGORY
    EVENT ---|"0..1"| R07{"event_target"} ---|"0..N"| ROOM_CODE
    TIME_POLL ---|"0..1"| R08{"poll_target"} ---|"0..N"| ROOM_CODE
    ROOM_CODE ---|"1"| R09{"validated_as"} ---|"0..N"| ROOM_ACCESS
    USER ---|"1"| R10{"validates"} ---|"0..N"| ROOM_ACCESS

    classDef default fill:#ffffff,stroke:#333333,color:#111111;
    classDef entity fill:#f3f3f3,stroke:#333333,color:#111111;
    classDef pk fill:#ffffff,stroke:#333333,color:#111111,text-decoration:underline;
    class CATEGORY,EVENT,EVENT_CATEGORY,ROOM_ACCESS,ROOM_CODE,TIME_POLL,USER entity;
```

ROOM_CODE以六位字串為鍵，event_id與poll_id恰一有值；同一對象可保留歷史多碼但至多一個目前有效碼，所有碼不移轉或回收。ROOM_ACCESS紀錄不是永久授權，EVENT_CATEGORY於發布時1～3項、草稿可0項的限制另由業務檢查。

## 圖 3 13 報名取消與邀請關聯投影

```mermaid
flowchart LR
    %% 矩形＝實體；菱形＝關聯；膠囊形＝主鍵屬性
    %% 線段上的基數沿用原圖的實體端讀法

    CANCELLATION_REQUEST["CANCELLATION_REQUEST"]
    EVENT["EVENT"]
    INVITATION["INVITATION"]
    REGISTRATION["REGISTRATION"]
    USER["USER"]
    WAITLIST_OFFER["WAITLIST_OFFER"]

    %% 主鍵屬性；同一實體若有兩個主鍵欄位，兩者共同組成主鍵
    CANCELLATION_REQUEST --- PK_CANCELLATION_REQUEST_request_id(["request_id"]):::pk
    EVENT --- PK_EVENT_event_id(["event_id"]):::pk
    INVITATION --- PK_INVITATION_invitation_id(["invitation_id"]):::pk
    REGISTRATION --- PK_REGISTRATION_registration_id(["registration_id"]):::pk
    USER --- PK_USER_user_id(["user_id"]):::pk
    WAITLIST_OFFER --- PK_WAITLIST_OFFER_offer_id(["offer_id"]):::pk

    %% 關聯與基數
    EVENT ---|"1"| R01{"restricts_access"} ---|"0..N"| INVITATION
    USER ---|"1"| R02{"receives"} ---|"0..N"| INVITATION
    USER ---|"1"| R03{"issues"} ---|"0..N"| INVITATION
    EVENT ---|"1"| R04{"receives"} ---|"0..N"| REGISTRATION
    USER ---|"1"| R05{"applies"} ---|"0..N"| REGISTRATION
    USER ---|"0..1"| R06{"reviews"} ---|"0..N"| REGISTRATION
    INVITATION ---|"0..1"| R07{"authorizes"} ---|"0..N"| REGISTRATION
    REGISTRATION ---|"1"| R08{"requests_cancellation"} ---|"0..1"| CANCELLATION_REQUEST
    USER ---|"0..1"| R09{"resolves"} ---|"0..N"| CANCELLATION_REQUEST
    EVENT ---|"1"| R10{"reserves_capacity"} ---|"0..N"| WAITLIST_OFFER
    USER ---|"1"| R11{"receives"} ---|"0..N"| WAITLIST_OFFER
    USER ---|"0..1"| R12{"manually_issues"} ---|"0..N"| WAITLIST_OFFER
    REGISTRATION ---|"0..1"| R13{"links_application"} ---|"0..N"| WAITLIST_OFFER

    classDef default fill:#ffffff,stroke:#333333,color:#111111;
    classDef entity fill:#f3f3f3,stroke:#333333,color:#111111;
    classDef pk fill:#ffffff,stroke:#333333,color:#111111,text-decoration:underline;
    class CANCELLATION_REQUEST,EVENT,INVITATION,REGISTRATION,USER,WAITLIST_OFFER entity;
```

每筆報名最多一筆取消申請；人工加入可暫無registration_id，但邀請始終綁定活動及本人。指定名單INVITATION與保留席位的WAITLIST_OFFER分開，不混用到期規則。

## 圖 3 14 獨立時間調查關聯投影

```mermaid
flowchart LR
    %% 矩形＝實體；菱形＝關聯；膠囊形＝主鍵屬性
    %% 線段上的基數沿用原圖的實體端讀法

    AVAILABILITY["AVAILABILITY"]
    EVENT["EVENT"]
    POLL_DATE["POLL_DATE"]
    POLL_INVITATION["POLL_INVITATION"]
    POLL_RESPONSE["POLL_RESPONSE"]
    POLL_SLOT["POLL_SLOT"]
    TIME_POLL["TIME_POLL"]
    USER["USER"]

    %% 主鍵屬性；同一實體若有兩個主鍵欄位，兩者共同組成主鍵
    AVAILABILITY --- PK_AVAILABILITY_response_id(["response_id"]):::pk
    AVAILABILITY --- PK_AVAILABILITY_slot_id(["slot_id"]):::pk
    EVENT --- PK_EVENT_event_id(["event_id"]):::pk
    POLL_DATE --- PK_POLL_DATE_poll_date_id(["poll_date_id"]):::pk
    POLL_INVITATION --- PK_POLL_INVITATION_invitation_id(["invitation_id"]):::pk
    POLL_RESPONSE --- PK_POLL_RESPONSE_response_id(["response_id"]):::pk
    POLL_SLOT --- PK_POLL_SLOT_slot_id(["slot_id"]):::pk
    TIME_POLL --- PK_TIME_POLL_poll_id(["poll_id"]):::pk
    USER --- PK_USER_user_id(["user_id"]):::pk

    %% 關聯與基數
    TIME_POLL ---|"0..1"| R01{"sources_drafts"} ---|"0..N"| EVENT
    USER ---|"1"| R02{"creates_poll"} ---|"0..N"| TIME_POLL
    TIME_POLL ---|"1"| R03{"proposes"} ---|"1..N"| POLL_DATE
    POLL_DATE ---|"1"| R04{"divides_into"} ---|"1..N"| POLL_SLOT
    TIME_POLL ---|"1"| R05{"receives"} ---|"0..N"| POLL_RESPONSE
    USER ---|"1"| R06{"submits"} ---|"0..N"| POLL_RESPONSE
    POLL_RESPONSE ---|"1"| R07{"selects"} ---|"0..N"| AVAILABILITY
    POLL_SLOT ---|"1"| R08{"selected_in"} ---|"0..N"| AVAILABILITY
    TIME_POLL ---|"1"| R09{"restricts_access"} ---|"0..N"| POLL_INVITATION
    USER ---|"1"| R10{"receives"} ---|"0..N"| POLL_INVITATION
    USER ---|"1"| R11{"issues"} ---|"0..N"| POLL_INVITATION

    classDef default fill:#ffffff,stroke:#333333,color:#111111;
    classDef entity fill:#f3f3f3,stroke:#333333,color:#111111;
    classDef pk fill:#ffffff,stroke:#333333,color:#111111,text-decoration:underline;
    class AVAILABILITY,EVENT,POLL_DATE,POLL_INVITATION,POLL_RESPONSE,POLL_SLOT,TIME_POLL,USER entity;
```

POLL_DATE→POLL_SLOT表達可選格點；POLL_RESPONSE表示會員提交，AVAILABILITY連到所勾格點。依FORM空集合建議可保留已回覆但0格的紀錄，不新增調查草稿流程。建立者與Admin只讀統計及參與名單，個人選擇只本人可見。

## 圖 3 15 簽到收藏與評論關聯投影

```mermaid
flowchart LR
    %% 矩形＝實體；菱形＝關聯；膠囊形＝主鍵屬性
    %% 線段上的基數沿用原圖的實體端讀法

    CHECK_IN["CHECK_IN"]
    EVENT["EVENT"]
    FAVORITE["FAVORITE"]
    REGISTRATION["REGISTRATION"]
    REVIEW["REVIEW"]
    USER["USER"]

    %% 主鍵屬性；同一實體若有兩個主鍵欄位，兩者共同組成主鍵
    CHECK_IN --- PK_CHECK_IN_checkin_id(["checkin_id"]):::pk
    EVENT --- PK_EVENT_event_id(["event_id"]):::pk
    FAVORITE --- PK_FAVORITE_user_id(["user_id"]):::pk
    FAVORITE --- PK_FAVORITE_event_id(["event_id"]):::pk
    REGISTRATION --- PK_REGISTRATION_registration_id(["registration_id"]):::pk
    REVIEW --- PK_REVIEW_review_id(["review_id"]):::pk
    USER --- PK_USER_user_id(["user_id"]):::pk

    %% 關聯與基數
    EVENT ---|"1"| R01{"receives"} ---|"0..N"| REGISTRATION
    USER ---|"1"| R02{"applies"} ---|"0..N"| REGISTRATION
    REGISTRATION ---|"1"| R03{"checked_in"} ---|"0..1"| CHECK_IN
    USER ---|"1"| R04{"operates"} ---|"0..N"| CHECK_IN
    EVENT ---|"1"| R05{"saved_as"} ---|"0..N"| FAVORITE
    USER ---|"1"| R06{"saves"} ---|"0..N"| FAVORITE
    EVENT ---|"1"| R07{"reviewed"} ---|"0..N"| REVIEW
    USER ---|"1"| R08{"authors"} ---|"0..N"| REVIEW
    CHECK_IN ---|"1"| R09{"qualifies"} ---|"0..N"| REVIEW
    USER ---|"0..1"| R10{"deletes"} ---|"0..N"| REVIEW

    classDef default fill:#ffffff,stroke:#333333,color:#111111;
    classDef entity fill:#f3f3f3,stroke:#333333,color:#111111;
    classDef pk fill:#ffffff,stroke:#333333,color:#111111,text-decoration:underline;
    class CHECK_IN,EVENT,FAVORITE,REGISTRATION,REVIEW,USER entity;
```

CHECK_IN連到已核准REGISTRATION，operator_id是操作人，參與者由報名取得；每報名至多一筆，跨歷史仍維持同會員同活動一次。REVIEW連到簽到，作者／活動須與原報名一致，管理刪文後禁止再發。

## 圖 3 16 通知治理與稽核關聯投影

```mermaid
flowchart LR
    %% 矩形＝實體；菱形＝關聯；膠囊形＝主鍵屬性
    %% 線段上的基數沿用原圖的實體端讀法

    ANNOUNCEMENT["ANNOUNCEMENT"]
    AUDIT_LOG["AUDIT_LOG"]
    EVENT["EVENT"]
    NOTIFICATION["NOTIFICATION"]
    REPORT["REPORT"]
    REPORT_REASON["REPORT_REASON"]
    REVIEW["REVIEW"]
    USER["USER"]

    %% 主鍵屬性；同一實體若有兩個主鍵欄位，兩者共同組成主鍵
    ANNOUNCEMENT --- PK_ANNOUNCEMENT_announcement_id(["announcement_id"]):::pk
    AUDIT_LOG --- PK_AUDIT_LOG_log_id(["log_id"]):::pk
    EVENT --- PK_EVENT_event_id(["event_id"]):::pk
    NOTIFICATION --- PK_NOTIFICATION_notification_id(["notification_id"]):::pk
    REPORT --- PK_REPORT_report_id(["report_id"]):::pk
    REPORT_REASON --- PK_REPORT_REASON_reason_id(["reason_id"]):::pk
    REVIEW --- PK_REVIEW_review_id(["review_id"]):::pk
    USER --- PK_USER_user_id(["user_id"]):::pk

    %% 關聯與基數
    EVENT ---|"1"| R01{"reviewed"} ---|"0..N"| REVIEW
    USER ---|"1"| R02{"authors"} ---|"0..N"| REVIEW
    EVENT ---|"1"| R03{"publishes"} ---|"0..N"| ANNOUNCEMENT
    USER ---|"1"| R04{"sends"} ---|"0..N"| ANNOUNCEMENT
    USER ---|"1"| R05{"receives"} ---|"0..N"| NOTIFICATION
    EVENT ---|"0..1"| R06{"relates_to"} ---|"0..N"| NOTIFICATION
    ANNOUNCEMENT ---|"0..1"| R07{"dispatches"} ---|"0..N"| NOTIFICATION
    USER ---|"1"| R08{"reports"} ---|"0..N"| REPORT
    REPORT_REASON ---|"1"| R09{"categorizes"} ---|"0..N"| REPORT
    EVENT ---|"0..1"| R10{"event_target"} ---|"0..N"| REPORT
    REVIEW ---|"0..1"| R11{"review_target"} ---|"0..N"| REPORT
    USER ---|"0..1"| R12{"handles"} ---|"0..N"| REPORT
    USER ---|"0..1"| R13{"actor"} ---|"0..N"| AUDIT_LOG

    classDef default fill:#ffffff,stroke:#333333,color:#111111;
    classDef entity fill:#f3f3f3,stroke:#333333,color:#111111;
    classDef pk fill:#ffffff,stroke:#333333,color:#111111,text-decoration:underline;
    class ANNOUNCEMENT,AUDIT_LOG,EVENT,NOTIFICATION,REPORT,REPORT_REASON,REVIEW,USER entity;
```

NOTIFICATION依收件人及來源事件去重，可無公告來源。REPORT只指向活動或評論其中之一；AUDIT_LOG.target_id為邏輯參照，並非跨表FK。狀態／原因初始選項見FORM建議，保留期限仍交實作設計。
