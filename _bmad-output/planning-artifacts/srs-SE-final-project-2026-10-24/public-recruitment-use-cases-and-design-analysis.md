# 公開招募與報名：實作使用案例、Mermaid 圖與設計模式分析

分析日期：2026-11-05（Asia/Taipei）。分析對象為目前工作區原始碼；本文件不修改應用程式，也不取代需求驗收。

需求來源：[軟體需求分析文件](軟體需求分析文件-活動報名與社交揪團平台.md)。範圍為使用者指定的 23 項 FR 與 UJ-1、UJ-2。本文使用 `PA-UC-*` 作為實作使用案例編號，避免與 SRS 既有 UC-01～UC-07 混淆。

## 1. 分析結論與讀圖方式

目前公開活動主流程為 **React → HTTP Adapter → FastAPI → Service → SQLAlchemy Core／MySQL**。公開探索的搜尋、篩選與排序在瀏覽器執行；新增報名、人工審核與編輯容量則由後端在活動列鎖及交易內處理。站內通知與報名／編輯同交易寫入；帳號 Email 先寫入 outbox，再由背景工作寄送。

依使用者目標整理出 **13 個已接入的使用案例**。Auto／Manual／額滿是「申請報名」的替代流程，不另外當成三個使用案例；權限驗證、容量計算、狀態推導是使用案例內的責任，也不是使用者獨立目標。

「公開招募與報名主流程已完成」不表示指定 FR 的完整條文全部實作：**FR-014 無房間碼操作入口；FR-013 目前只有 Public；FR-062 尚無完整邀請、取消及治理事件；FR-078 尚缺撤銷待處理 Email 變更鏈。** 這與既有[第一週驗收紀錄](../../../deploy/app/WEEK-ONE-ACCEPTANCE.md)的範圍說明一致。

讀圖約定：

- 使用案例圖以 Mermaid `flowchart` 的橢圓節點與系統邊界表達 UML 使用案例概念；**不是原生 UML use-case 語法**。實線為 actor 關聯；不把先後順序誤畫成 `include`／`extend`。
- 泳道圖以 `subgraph` 表達責任泳道；**不是具正式 token 語意的 UML Activity Diagram 或 BPMN**。實際排版會依 Mermaid renderer 調整。
- 循序圖使用 Mermaid `sequenceDiagram`。`DB` 生命線代表 Service 經 SQLAlchemy Core 存取 MySQL，並非程式存在一個具領域方法的 DB Manager。
- 主圖依現有程式繪製；圖後的重構方案才是建議。Email 服務是外部協作者，背景工作及資料庫屬系統內部。
- 所有 mutation 都受 `main.py:69` 的請求 guard 與輸入驗證保護；Service 的交易中若拋出例外則回滾。為保持可讀性，部分圖省略這段共同機制。
- 沒有點擊每個前端頁面就重新取得專用 API 的設計：頁面多半讀共用 snapshot；成功寫入後 `refresh()` 再呼叫 `GET /api/state`，另每 15 秒輪詢。

## 2. 程式碼證據索引

行號依本次分析快照；後續修改可能位移。

| 代號 | 程式位置與責任 |
| --- | --- |
| C1 | [App.jsx](../../../code/frontend/src/App.jsx#L16)：16 載入正式 repository；192～271 為初始化、refresh、15 秒輪詢及 run；342 起為 Context 傳遞。 |
| C2 | [repository.js](../../../code/frontend/src/repository.js#L2)：2～35 封裝 fetch／錯誤；38～89 對外提供 snapshot、帳號、活動、報名、審核與通知方法。 |
| C3 | [Account.jsx](../../../code/frontend/src/pages/Account.jsx#L27)：27 起 AuthPage；71～114 帳號各流程提交。 |
| C4 | [Explore.jsx](../../../code/frontend/src/pages/Explore.jsx#L146)：146 探索、355 詳情、402 報名、572 本人報名、676 通知。 |
| C5 | [Hosting.jsx](../../../code/frontend/src/pages/Hosting.jsx#L40)：40 主辦工作台、164 管理名單、184 審核提交、406 編輯器、444 儲存／發布。 |
| C6 | [前端 domain.js](../../../code/frontend/src/domain.js#L88)：88 狀態推導、98 審核時窗、104 人數、109 順位、208 篩選與排序；驗證函式也留在此檔。 |
| C7 | [main.py](../../../code/backend/app/main.py#L22)：22 建立 app／組裝依賴；28～44 信件 worker；50～89 錯誤處理／guard／限流；100～175 API。 |
| C8 | [service.py：帳號](../../../code/backend/app/service.py#L42)：42 current、55 session、61 rate、74 queue、78 issue、99 register、112 login、123 logout、128 request_mail、138 consume。 |
| C9 | [service.py：活動及報名](../../../code/backend/app/service.py#L170)：170 host_ids、174 event_locked、180／184 人數、189 notify、193 save_event、232 apply、250 review、272 mark_read。 |
| C10 | [service.py：讀取模型](../../../code/backend/app/service.py#L281)：281 public_user、289 snapshot、295 _snapshot，涵蓋可見活動、主辦、報名、順位、個資裁切與本人通知。 |
| C11 | [後端 domain.py](../../../code/backend/app/domain.py#L57)：57～111 輸入 DTO；114 registration_values；141 event_values；188 event_status；204 can_review。 |
| C12 | [mail.py](../../../code/backend/app/mail.py#L11)：11 deliver_pending；17 鎖一筆 outbox；26 Gmail／SMTP 分流；35 失敗保留；39 成功清除信文。[gmail.py](../../../code/backend/app/gmail.py#L17)：17 send_gmail，轉換 MIME／HTTP 與供應商錯誤。 |
| C13 | [db.py](../../../code/backend/app/db.py#L36)：36 Database；38 引擎與隔離層級；40 連線時區事件；47 reflect、50 table、53 migrate。 |
| C14 | [schema.sql](../../../code/database/schema.sql#L178)：178 event；283 event_category；347 registration；487 notification；498 通知事件／收件者唯一鍵。 |
| C15 | [RequireMember](../../../code/frontend/src/ui.jsx#L198)：198 前端會員入口保護；安全判斷仍由後端負責。 |

正式網站 `App.jsx` 載入 `repository.js`。`mock-repository.js` 只被舊前端測試引用，不納入以下正式循序圖。

## 3. 使用案例清單

| ID | 使用案例／主要 actor | 前置條件、結果與替代流程 | FR／旅程 | 實作證據 |
| --- | --- | --- | --- | --- |
| PA-UC-01 | 註冊帳號／訪客 | 年滿 18 歲、Email 唯一、欄位合法；建立未驗證帳號、Session、驗證信 outbox。未驗證不能執行有效會員操作。 | 001；UJ-1／2 前置 | C3、C7、C8 register、C11 |
| PA-UC-02 | 驗證 Email／帳號持有人 | 開啟信件連結後提交確認；30 分鐘、一次性、用途與目標 Email 正確才驗證。可申請重寄並撤銷舊連結。 | 001、003；UJ-1／2 前置 | C3、C8 request_mail／issue／consume、C12 |
| PA-UC-03 | 登入／登出／帳號持有人 | 登入驗證密碼及 ACTIVE 帳號，建立 Cookie Session；登出移除目前 Session。未驗證者可登入，但會員操作仍受限制。 | 001、003 | C3、C7、C8 login／logout／current |
| PA-UC-04 | 忘記密碼與重設／帳號持有人 | 申請一律回一致訊息；符合資格才寄連結。重設成功撤銷全部 Session、使重設鏈失效、排入完成通知，重新登入。 | 078 | C3、C8 request_mail／consume、C12 |
| PA-UC-05 | 探索公開活動與查看詳情／訪客、會員 | 取得公開 snapshot；在瀏覽器依關鍵字、日期、地區、類型與分類 OR 篩選，依活動日或發布日排序；顯示全部分類。 | 006～009；UJ-2 | C4、C6 filterEvents、C10 |
| PA-UC-06 | 建立／儲存活動草稿／有效會員、既有主辦團隊 | 新建最低要求名稱，已填欄位仍驗證；設定 Public、Auto／Manual、容量、時間、分類。儲存後只對有管理權者顯示。 | 012、013、015、003；UJ-1 | C5、C9 save_event、C11 event_values |
| PA-UC-07 | 發布活動／有效會員、既有主辦團隊 | 可直接新建並發布，或發布既有草稿。必填、時間、分類合法且報名截止未過；建立 published_at，讀取時衍生 SCHEDULED／OPEN。 | 013、015、016、023；UJ-1 | C5、C9 save_event、C11 |
| PA-UC-08 | 編輯已發布活動／主辦團隊 | 活動未取消／下架且早於開始前 30 分鐘；鎖定起訖、報名開始與審核模式，容量不得低於已核准＋有效保留。地點／地區異動通知有效報名者。 | 003、017、062；UJ-1 | C5、C9 save_event／notify、C11 |
| PA-UC-09 | 查看主辦活動及報名名單／主辦團隊 | 本人 Owner 或有效共辦；查看狀態、容量與各報名狀態。受權主辦可看報名者姓名／Email／性別，不得取得生日。 | 003、022、023；UJ-1 | C5 Hosting／ManageEvent、C10 |
| PA-UC-10 | 申請公開活動報名／有效會員 | 公開且 OPEN、非主辦、無有效重複報名。Manual→PENDING；Auto有容量→APPROVED；Auto額滿→WAITLISTED。寫入本人及 Owner 通知。 | 003、031～033、041、062；UJ-2 | C4、C9 apply、C11 event_status |
| PA-UC-11 | 人工審核報名／主辦團隊 | 簽到開放前、活動合法、該筆 PENDING。拒絕必填原因；核准時重驗容量→APPROVED／WAITLISTED。留存審核者、時間及本人通知。 | 003、034、062；UJ-1／2 | C5 ManageEvent、C9 review |
| PA-UC-12 | 查看本人報名結果與順位／有效會員 | snapshot 回傳本人在可見活動中的報名及歷史、候補順位。UI 支援全部／核准／待審／候補／拒絕；取消無獨立分頁且無取消操作。 | 003、038；UJ-2 | C4 Registrations、C10、C6 waitlistRank |
| PA-UC-13 | 查看通知及更新已讀／有效會員 | 查本人通知；單筆或全部標記已讀。後端 update 條件綁定本人，指定他人 ID 只會更新 0 筆。 | 003、062、063 | C4 Notifications、C9 mark_read、C10 |

共辦的任命操作不在這次已實作使用案例內；但資料庫中的有效共辦身分已被權限檢查及管理畫面使用。

### 3.1 指定需求的實作邊界

下表表示靜態程式覆蓋，並非本次驗收通過宣告。

| FR | 對應 PA-UC | 本次看見的實作與限制 |
| --- | --- | --- |
| FR-001 | 01～03 | 註冊、年齡／Email 唯一、驗證、登入／登出。 |
| FR-003 | 02、03、06～13 | mutation 重驗有效會員、角色及時窗；snapshot 裁切資料。尚無全部存取模式的權限流程。 |
| FR-006 | 05 | Public 已發布可見活動；詳情取 snapshot 既有資料。 |
| FR-007 | 05 | 前端篩選、分類 OR；以活動陣列篩選，因此多分類命中不複製活動。 |
| FR-008 | 05 | 前端以 startAt 升冪或 publishedAt 降冪排序；ID 次排序。 |
| FR-009 | 05 | 類型及全部分類顯示；前端分類名稱為硬編碼清單。 |
| FR-012 | 06 | 草稿與完整欄位儲存；已填資料仍須合法。 |
| FR-013 | 06、07 | 部分：Auto／Manual 可選，但 `event_values()` 固定 `PUBLIC`；無其他存取模式。 |
| FR-014 | 無 | 未接入：EventInput 無房間碼，無設定／查重 API。房間碼資料表存在不等於功能完成。 |
| FR-015 | 06、07 | Public 時間順序及容量；開始前 90 分鐘截止、開始前 30 分鐘簽到界線有規則。完整邀請／遞補流程未接入。 |
| FR-016 | 07 | Public 直接發布／草稿發布。 |
| FR-017 | 08 | 一般欄位、容量、模式時間鎖定、地點通知；延後截止只檢查現任 Owner，尚未核對 created_by，見 R2。 |
| FR-022 | 09 | Owner／未移除共辦可見自己的工作台。 |
| FR-023 | 05、07～12 | `event_status()` 讀取時推導；不是排程更新所有狀態。取消／下架可辨識，但無治理操作入口，待處理報名到期也未結案。 |
| FR-031 | 10 | Public OPEN／有效會員／主辦互斥／有效報名不重複。 |
| FR-032 | 10 | Public Auto 容量分流；Private／Invitation-only 未接入。 |
| FR-033 | 10 | Manual 建立 PENDING，不納入 approved_count。 |
| FR-034 | 11 | Public 待審核准／拒絕；核准時重驗已核准＋保留容量。 |
| FR-038 | 12 | 本人狀態、拒絕歷史、候補順位；未實作取消流程。下架等不可見活動的報名不回傳，見 R3。 |
| FR-041 | 10 | 後端禁止 Owner 及未移除共辦自報。 |
| FR-062 | 08、10、11、13 | 部分：新報名、核准／拒絕、轉候補、地點異動；完整邀請、取消與治理事件未接入。人工審核只新增報名者通知。 |
| FR-063 | 13 | 本人列表、單筆／全部已讀；以輪詢更新，無推播。 |
| FR-078 | 04 | 核心重設、一次性 token、撤銷所有 Session、Email 完成通知；未撤銷待處理 Email 變更鏈，見 R1。 |

UJ-1 對應 06→07→09→11，並可經 08 調整招募資訊；UJ-2 對應 05→10→12／13。若需帳號，先經 01→02→03；04 是帳號復原替代流程。「招到 5 人」是故事中的目標例子，程式沒有達標後自動成團的額外使用案例。

## 4. UML 使用案例圖（Mermaid 表示）

### UC-D1 帳號與身分

「帳號持有人」包含未驗證會員及忘記密碼者，不能直接等同有效會員。Email 服務只關聯需要寄信的使用案例。

```mermaid
flowchart LR
    G["«actor» 訪客"]
    H["«actor» 帳號持有人"]
    M["«external actor» Email 服務"]
    subgraph SYS["JoinPal：帳號與身分"]
        U01(["PA-UC-01 註冊帳號"])
        U02(["PA-UC-02 驗證 Email／重寄"])
        U03(["PA-UC-03 登入／登出"])
        U04(["PA-UC-04 忘記密碼與重設"])
    end
    G --- U01
    H --- U02
    H --- U03
    H --- U04
    M --- U01
    M --- U02
    M --- U04
```

### UC-D2 公開招募與報名

角色均為操作時的身分；同一會員可以在不同活動分別擔任主辦或參與者。有效會員繼承訪客的探索能力；主辦團隊與申請者繼承有效會員能力。圖省略這些泛化箭頭，直接列出操作關聯，避免用流程箭頭冒充 UML 泛化。

```mermaid
flowchart LR
    G["«actor» 訪客／會員"]
    V["«actor» 有效會員"]
    H["«actor» 主辦團隊：Owner／共辦"]
    P["«actor» 報名會員"]
    subgraph SYS["JoinPal：Public 公開招募與報名"]
        U05(["PA-UC-05 探索／篩選／排序／詳情"])
        U06(["PA-UC-06 建立／儲存草稿"])
        U07(["PA-UC-07 發布活動"])
        U08(["PA-UC-08 編輯已發布活動"])
        U09(["PA-UC-09 查看主辦活動及名單"])
        U10(["PA-UC-10 申請公開報名"])
        U11(["PA-UC-11 人工審核"])
        U12(["PA-UC-12 本人報名／順位"])
        U13(["PA-UC-13 本人通知／已讀"])
    end
    G --- U05
    V --- U06
    V --- U07
    V --- U10
    V --- U13
    H --- U06
    H --- U07
    H --- U08
    H --- U09
    H --- U11
    H --- U13
    P --- U12
    P --- U13
```

圖中有效會員與「發布」的關聯包含直接新建並發布；操作既有草稿則必須具該活動管理權。「本人查詢」可包含被拒絕的申請者，並不要求 APPROVED。

## 5. 泳道圖

### SW-D1 帳號註冊與驗證（PA-UC-01～03）

```mermaid
flowchart LR
    subgraph L1["使用者"]
        A([開始]) --> B[填寫註冊資料]
        H[開啟信件連結並確認]
        K[登入／繼續原 Session]
        Z([可執行有效會員操作])
    end
    subgraph L2["React／HTTP Adapter"]
        C[POST register]
        I[POST verify]
        L[刷新 snapshot 與會員狀態]
        E1[顯示欄位或連結錯誤]
    end
    subgraph L3["FastAPI／Service／MySQL"]
        D{欄位、18 歲、Email 唯一？}
        E[交易：建立帳號、驗證鏈、Session、outbox]
        J{驗證鏈合法且未到期／未使用？}
        J2[交易：驗證帳號並消耗 token]
    end
    subgraph L4["內部背景 worker／外部寄信服務"]
        F[worker 取已提交 outbox]
        G[SMTP／Gmail 投遞]
    end
    B --> C --> D
    D -->|否| E1
    D -->|是| E --> F --> G --> H
    H --> I --> J
    J -->|否| E1
    J -->|是| J2 --> L --> K --> Z
```

未登入者驗證完成後仍須登入；註冊時已有 Session 者可刷新後繼續。投遞失敗保留 outbox 重試，不回滾註冊；使用者也可重寄驗證信。

### SW-D2 公開招募、Auto／Manual 與結果（UJ-1、UJ-2）

```mermaid
flowchart LR
    subgraph H["主辦團隊"]
        H1[建立草稿並設定模式]
        H2[發布活動]
        H3[開啟工作台處理待審]
        H4{核准或拒絕？}
    end
    subgraph P["訪客／報名會員"]
        P1[搜尋／篩選／排序公開活動]
        P2[查看詳情；登入且驗證後確認報名]
        P3[我的報名／通知查看結果]
    end
    subgraph UI["React／HTTP Adapter"]
        U1[提交活動與刷新 snapshot]
        U2[瀏覽器 filterEvents]
        U3[POST registrations]
        U4[POST review]
        U5[成功後 refresh；另 15 秒輪詢]
    end
    subgraph S["FastAPI／Service／MySQL"]
        S1[驗權、欄位驗證；交易儲存／發布]
        S2[回傳可見活動 snapshot]
        S3{活動列鎖內：身分、OPEN、非主辦、未重複？}
        S4{審核模式？}
        S5[寫 PENDING；不占正式容量]
        S6{已核准＋有效保留小於容量？}
        S7[寫 APPROVED]
        S8[寫 WAITLISTED]
        S9[同交易寫報名者及 Owner 通知並提交]
        S10{重驗主辦、時窗、PENDING？}
        S11[寫 REJECTED 與必填原因]
        S12{鎖內重算容量足夠？}
        S13[更新 APPROVED 或 WAITLISTED]
        S14[同交易記審核者／時間、報名者通知並提交]
        X[回滾並回傳錯誤]
    end
    H1 --> H2 --> U1 --> S1 --> S2
    S2 --> P1 --> U2 --> P2 --> U3 --> S3
    S3 -->|否| X
    S3 -->|是| S4
    S4 -->|Manual| S5 --> S9
    S4 -->|Auto| S6
    S6 -->|是| S7 --> S9
    S6 -->|否| S8 --> S9
    S9 --> U5 --> P3
    S5 -.->|待審名單經 snapshot 顯示| H3
    H3 --> H4 --> U4 --> S10
    S10 -->|否| X
    S10 -->|是且拒絕| S11 --> S14
    S10 -->|是且核准| S12 --> S13 --> S14
    S14 --> U5
```

虛線表示後續由主辦讀取待審名單，並非未提交交易就觸發主辦工作。候補接受／自動遞補邀請不在這個已接入流程中。

### SW-D3 編輯已發布活動與地點通知（PA-UC-08）

```mermaid
flowchart LR
    subgraph H["主辦團隊"]
        A[修改活動資訊]
        Z[查看更新結果]
    end
    subgraph UI["React／HTTP Adapter"]
        B[PUT event：完整表單]
        K[refresh snapshot]
        X[顯示錯誤]
    end
    subgraph S["Service／MySQL"]
        C[BEGIN；驗有效會員；鎖活動列]
        D{具管理權且尚可編輯？}
        E{欄位合法、鎖定值未改、容量足夠？}
        F{地點或地區異動？}
        G[查 PENDING／WAITLISTED／APPROVED 收件者]
        H[同交易寫站內通知、更新活動及分類]
        I[更新活動及分類]
        J[COMMIT]
        R[ROLLBACK]
    end
    A --> B --> C --> D
    D -->|否| R --> X
    D -->|是| E
    E -->|否| R
    E -->|是| F
    F -->|是| G --> H --> J
    F -->|否| I --> J
    J --> K --> Z
```

## 6. 循序圖及逐案設計模式

模式判讀採角色與協作結構，不單憑函式名稱。下列 P1～P6 是已見結構；其中 P2～P6 多為架構／企業應用模式或設計原則，不能全部稱為 GoF 23 種模式。

| 代號 | 已見模式／結構 | 角色對應與判讀界線 |
| --- | --- | --- |
| P1 | **Adapter** | React 為 Client；repository 對外方法為 Target；fetch／HTTP API 為 Adaptee。它把畫面使用的方法、參數、Cookie 與錯誤轉為 HTTP。這是函式式 Adapter，不要求繼承類別。 |
| P2 | **Application Service／Transaction Script** | FastAPI route 委派 `Service`；每個方法協調權限、規則、SQL 與交易。符合應用服務／程序式使用案例實作；對 route 有簡化入口的 Facade 效果，但 Service 自身仍包含大量細節。 |
| P3 | **DTO／Transfer Object Assembler** | Pydantic Input 子類為輸入 DTO；`_snapshot()`／`public_user()` 把資料列轉為輸出 dict、隱去秘密／生日。是資料傳輸與組裝結構，不是具行為的領域實體。 |
| P4 | **Intercepting Filter** | `guard` 在 API 寫入前統一檢查來源／header／內容長度，屬 middleware 的攔截過濾責任；它不取代 Service 的逐次授權。 |
| P5 | **Transactional Outbox** | `queue()` 與帳號／token 變更同交易寫入 outbox；worker 之後投遞並記錄結果。此為可靠訊息架構模式，非 PPT 第 17 章的 GoF Command。可能重複投遞，不保證 exactly-once。 |
| P6 | **依賴注入／Composition Root** | `create_app()` 組裝 Database、Settings、Service；`Service(db, settings)` 接收依賴。這是手動 DI／組裝入口，並非有多型產品建立 hook 的 GoF Factory Method。 |

各 mutation 的 `with engine.begin()` 是真實交易邊界；**SQLAlchemy Core 的這種用法不等於自製 Unit of Work 或 ORM change tracking**。以下圖中的 SQL／方法名稱按程式抽象，未逐條列出每個 SELECT。

### SEQ-01／PA-UC-01 註冊帳號

```mermaid
sequenceDiagram
    autonumber
    actor U as 訪客
    participant UI as AuthPage
    participant R as HTTP Adapter
    participant A as FastAPI
    participant S as Service
    participant D as domain.py
    participant DB as MySQL
    U->>UI: 提交註冊資料
    UI->>R: register(values)
    R->>A: POST /api/auth/register
    A->>A: guard、RegistrationInput、IP 限流
    A->>S: register(values)
    S->>D: registration_values：欄位、生日、年齡、密碼
    D-->>S: 正規化資料或 Problem
    S->>S: Argon2 雜湊密碼
    S->>DB: BEGIN；檢查 Email 唯一
    S->>DB: INSERT user
    S->>S: issue(VERIFY)：產生 30 分鐘 token
    S->>DB: INSERT email_verification 與 api_mail_outbox
    S->>DB: INSERT api_session；COMMIT
    S->>DB: 獨立限流交易記錄驗證信冷卻
    S-->>A: Session token
    A->>S: logout(舊 Cookie Session)
    A-->>R: 201；Set-Cookie HttpOnly
    R-->>UI: 成功
    UI->>R: snapshot()
    R->>A: GET /api/state
    A-->>UI: 經 adapter 回傳未驗證會員 snapshot
    UI-->>U: 前往驗證頁
    Note over DB,S: 寄信 worker 另次讀取已提交 outbox；不在註冊請求內直接投遞
```

**已使用：P1、P2、P3、P4、P5。** 證據：C2、C7、C8:74～110、C11:114。註冊資料、驗證鏈、Session 與 outbox 共同提交；不是 Composite，因為這些資料沒有共享 Component 介面及遞迴 whole-part 操作。建議見 R1、R5：將帳號責任獨立，保留交易式 outbox。

### SEQ-02／PA-UC-02 驗證 Email／重寄

```mermaid
sequenceDiagram
    autonumber
    actor U as 帳號持有人
    participant UI as AuthPage
    participant A as Adapter／FastAPI
    participant S as Service
    participant DB as MySQL
    participant W as 內部 Mail Worker
    participant M as 外部 SMTP／Gmail
    opt 申請重寄
        U->>UI: 填 Email 並送出
        UI->>A: POST verification-email
        A->>S: request_mail(email, VERIFY)
        S->>DB: 限流；BEGIN；鎖 user
        S->>DB: 符合條件才撤銷舊鏈、建新鏈及 outbox；COMMIT
        S-->>UI: 經 API 回一致申請訊息
    end
    W->>DB: 交易鎖定可重試 outbox
    W->>M: SMTP send_message 或 send_gmail
    alt 投遞成功
        W->>DB: 寫 sent_at；清除信文；COMMIT
        M-->>U: 收到驗證連結
    else 投遞失敗
        W->>DB: attempts 加一；保留信文；COMMIT
        Note over W,DB: 後續輪詢重試，最多 20 次
    end
    U->>UI: 開啟連結並按確認
    UI->>A: POST verify(token)
    A->>S: consume(token)
    S->>DB: BEGIN；鎖 user，再鎖驗證鏈
    S->>S: 驗未使用、未到期、目前 Email、REGISTRATION 用途
    alt 有效
        S->>DB: 更新 email_verified_at、used_at；COMMIT
        A-->>UI: 成功；UI 刷新 snapshot
        UI-->>U: 信箱驗證完成
    else 無效／重用／到期
        S->>DB: ROLLBACK
        A-->>UI: Problem 錯誤
    end
```

**已使用：P1、P2、P3、P4、P5。** `send_gmail()` 另外承擔供應商 Adapter：把 EmailMessage 轉 MIME／base64url／REST，統一為 GmailDeliveryError（C12）。`if mail_transport` 是條件分派，尚無可注入的 MailTransport Strategy；建議在新增第三種供應商或投遞政策時引入，見 R7。

### SEQ-03／PA-UC-03 登入／登出

```mermaid
sequenceDiagram
    autonumber
    actor U as 帳號持有人
    participant UI as AuthPage／Shell
    participant A as HTTP Adapter／FastAPI
    participant S as Service
    participant DB as MySQL
    alt 登入
        U->>UI: Email 與密碼
        UI->>A: POST login
        A->>A: guard、LoginInput、IP 限流
        A->>S: login(values)
        S->>DB: BEGIN；SELECT user FOR UPDATE
        S->>S: Argon2 驗證；帳號不存在也驗 DUMMY_HASH
        S->>S: 要求帳號 ACTIVE
        S->>DB: 建立 7 日 Session 雜湊；COMMIT
        S-->>A: 新 Session token
        A->>S: logout(原 Cookie token)
        A-->>UI: HttpOnly Cookie；UI 刷新 snapshot
    else 登出
        U->>UI: 按登出
        UI->>A: POST logout
        A->>S: logout(token)
        S->>DB: 交易刪除該 Session
        A-->>UI: 清除 Cookie；UI 刷新 snapshot
    end
    Note over S,DB: 登入可為未驗證帳號；受限 mutation 另外用 current(verified=True) 檢查
```

**已使用：P1、P2、P3、P4。** `current()` 是授權／驗證 helper，不因「控制存取」就構成 GoF Protection Proxy：沒有一個實作相同 Subject 介面的代理物件。`create_app()` 也不是 Singleton；每次呼叫能建立不同 app，測試正是如此。

### SEQ-04／PA-UC-04 忘記密碼與重設

```mermaid
sequenceDiagram
    autonumber
    actor U as 帳號持有人
    participant UI as AuthPage
    participant A as HTTP Adapter／FastAPI
    participant S as Service
    participant DB as MySQL
    participant W as 內部 Mail Worker
    participant M as 外部 Email 服務
    U->>UI: 提交 Email
    UI->>A: POST password-email
    A->>S: request_mail(email, RESET)
    S->>DB: 限流；BEGIN；鎖定該 Email 帳號
    opt 存在且目前 Email 已驗證
        S->>DB: 撤銷舊重設鏈；建立 30 分鐘 token 雜湊及 outbox
    end
    S->>DB: COMMIT
    A-->>UI: 一致申請訊息
    W->>DB: 取已提交 outbox
    W->>M: 寄重設連結；失敗則保留重試
    M-->>U: 重設 Email
    U->>UI: 開啟連結，輸入新密碼與確認
    UI->>A: POST reset-password
    A->>S: consume(token, reset)
    S->>S: 密碼政策／兩次一致
    S->>DB: BEGIN；鎖帳號，再鎖重設鏈
    S->>S: 驗期限／未用／未撤銷／目前已驗證 Email／不同舊密碼
    alt 合法
        S->>DB: 更新 Argon2 密碼；刪全部 Session
        S->>DB: 撤銷該帳號重設鏈；標記 used_at；寫完成通知 outbox
        S->>DB: COMMIT
        A-->>UI: 清除 Cookie；成功
        UI-->>U: 要求重新登入
        W->>DB: 之後取出已提交的完成通知 outbox
        W->>M: 投遞完成通知；失敗不回復已重設密碼
    else 密碼或憑證無效
        S->>DB: 交易已開始者 ROLLBACK
        A-->>UI: 錯誤；不消耗仍有效 token
    end
```

**已使用：P1～P5。** P5 保證密碼更新與「應寄完成通知」紀錄同交易提交，不保證外部立即收信。`consume(reset=None)` 用參數同時承擔兩種流程，沒有基底類演算法及子類 hook，因此不是 Template Method。建議拆成具名帳號操作並補 Email 變更鏈撤銷，見 R1、R5；不得把 SMTP／Gmail 的發信失敗變成密碼回滾。

### SEQ-05／PA-UC-05 探索活動與詳情

```mermaid
sequenceDiagram
    autonumber
    actor U as 訪客／會員
    participant UI as App／Explore／EventDetail
    participant R as HTTP Adapter
    participant A as FastAPI
    participant S as Service
    participant DB as MySQL
    participant D as 前端 domain.js
    UI->>R: 初始化或 15 秒輪詢 snapshot()
    R->>A: GET /api/state
    A->>S: snapshot(cookieToken)
    S->>DB: BEGIN REPEATABLE READ；查目前使用者與管理關係
    S->>DB: 可見活動、分類、團隊、人數與必要資料
    S->>S: _snapshot／public_user 組裝並裁切
    S->>DB: 結束讀取交易
    S-->>UI: 經 API／adapter 回傳 snapshot
    U->>UI: 調整關鍵字／日期／地區／類型／分類／排序
    UI->>D: filterEvents(state.events, filters, now)
    D-->>UI: 分類 OR、條件 AND、唯一活動、排序結果
    UI-->>U: 顯示列表及全部分類
    U->>UI: 點選活動詳情
    UI->>UI: 從 state.events 取資料並檢查公開可見
    UI-->>U: 顯示詳情及報名入口／狀態
    Note over UI,A: 篩選與開啟詳情沒有專用搜尋／單場詳情 API
```

**已使用：P1、P2、P3。** `filterEvents()` 的 filter／sort 與資料列遍歷使用語言／集合函式，沒有本專案自製 Aggregate／Iterator 類別；不能把每個迴圈當成有意導入 GoF Iterator。也沒有 SearchStrategy 物件。主要調整是將大資料量查詢與分頁移到後端，見 R6。

### SEQ-06／PA-UC-06 建立／儲存草稿

```mermaid
sequenceDiagram
    autonumber
    actor U as 有效會員／主辦團隊
    participant UI as EventEditor
    participant A as HTTP Adapter／FastAPI
    participant S as Service
    participant D as domain.py
    participant DB as MySQL
    U->>UI: 儲存草稿
    UI->>A: POST 或 PUT events，publish=false
    A->>S: save_event(token, values, false, event_id)
    S->>DB: BEGIN；current(verified=True)
    opt 編輯既有草稿
        S->>DB: SELECT event FOR UPDATE
        S->>S: 驗主辦團隊權限
    end
    S->>DB: 查啟用分類 ID
    S->>D: event_values(values, false, allowed)
    D-->>S: 名稱必填、已填值合法；visibility=PUBLIC
    alt 新草稿
        S->>DB: INSERT event；owner_id=created_by=本人
    else 既有草稿
        S->>DB: UPDATE event；刪舊分類關聯
    end
    S->>DB: 寫分類關聯；COMMIT
    S-->>UI: 經 API 回傳 event_id
    UI->>A: GET state 刷新
    UI-->>U: 草稿已儲存；前往主辦工作台
```

**已使用：P1、P2、P3、P4。** `save_event()` 是 Transaction Script，沒有 Event／Category 領域物件的遞迴 Component 結構，故不是 Composite。`event_values()` 將所有輸入固定為 Public；其他模式須先新增規則與授權再接入，見 R8。

### SEQ-07／PA-UC-07 發布活動

```mermaid
sequenceDiagram
    autonumber
    actor U as 有效會員／主辦團隊
    participant UI as EventEditor
    participant A as HTTP Adapter／FastAPI
    participant S as Service
    participant D as domain.py
    participant DB as MySQL
    U->>UI: 發布活動
    UI->>A: POST 新活動或 PUT 既有草稿，publish=true
    A->>S: save_event(token, values, true, event_id)
    S->>DB: BEGIN；驗有效會員
    opt 已有草稿
        S->>DB: 鎖活動列並查主辦團隊
        S->>S: 驗管理權
    end
    S->>DB: 查合法分類
    S->>D: event_values：完整必填、時間順序、分類、容量
    D-->>S: 可發布資料
    S->>S: 要求 registration_end_at 大於現在
    S->>DB: 寫活動、published_at、status=SCHEDULED 與分類；COMMIT
    S-->>UI: event_id
    UI->>A: GET state 刷新
    A->>S: snapshot()
    S->>D: event_status(event, now)
    D-->>S: 依時間推導 SCHEDULED／OPEN
    S-->>UI: 經 API 回傳活動快照
    UI-->>U: 顯示公開活動詳情
```

**已使用：P1～P4。** 狀態字串與 `event_status()` 的 if 判斷不構成 GoF State；並無 EventState 介面及狀態物件委派。發布時資料庫先寫 SCHEDULED，API 顯示值才依時間推導，不能把圖解讀成排程已寫入 OPEN。建議先集中時間規則及可用動作，狀態行為變複雜才考慮 State，見 R4。

### SEQ-08／PA-UC-08 編輯已發布活動

```mermaid
sequenceDiagram
    autonumber
    actor H as 主辦團隊
    participant UI as EventEditor
    participant A as HTTP Adapter／FastAPI
    participant S as Service
    participant D as domain.py
    participant DB as MySQL
    H->>UI: 修改一般欄位／容量／合法截止
    UI->>A: PUT /api/events/id，完整 values
    A->>S: save_event(token, values, publish, id)
    S->>DB: BEGIN；驗有效會員；鎖 event
    S->>S: host_ids 與 can_review：主辦權／開始前 30 分鐘
    S->>DB: 查啟用分類＋原已用分類
    S->>D: event_values：按完整發布規則驗證
    S->>S: 比對鎖定欄位；延後截止目前只驗現任 Owner 及 OPEN
    S->>DB: 查 APPROVED 數與未到期 waitlist_offer 數
    S->>S: capacity 不低於占用
    opt location 或 region 改變
        S->>DB: 查 ACTIVE 報名者
        loop 每個有效報名者
            S->>DB: INSERT notification，共用該次 source_event_key
        end
    end
    S->>DB: UPDATE event；重寫分類關聯；COMMIT
    S-->>UI: event_id；成功後刷新 snapshot
    UI-->>H: 活動已更新
    Note over S,DB: 任一 SQL 失敗，活動及通知一併回滾
```

**已使用：P1～P4。** 地點通知是同步呼叫 `notify()` 寫 SQL，沒有 Publisher／Subscriber／Listener 協作，因此不是 Observer，也不經 Email outbox。相同事件來源＋收件者的唯一鍵支援去重。延後截止欠缺原始主辦判定是具體規則缺口，見 R2。

### SEQ-09／PA-UC-09 查看主辦活動與名單

```mermaid
sequenceDiagram
    autonumber
    actor H as 主辦團隊
    participant UI as Hosting／ManageEvent
    participant A as App／Adapter／FastAPI
    participant S as Service
    participant DB as MySQL
    A->>S: snapshot(cookieToken)
    S->>DB: REPEATABLE READ；查 user
    S->>DB: 查 owner_id=本人及未移除共辦的 managed event IDs
    S->>DB: 查可見活動、managed 場次報名、人數及必要使用者
    S->>S: public_user：報名者可授權三欄；生日只給本人
    S-->>A: users／events／registrations snapshot
    A-->>UI: Context 更新
    H->>UI: 開啟主辦工作台，選一場活動
    UI->>UI: 再比對 ownerId／cohostIds，篩選該場名單
    UI-->>H: 活動狀態、數量、申請者與操作入口
    Note over UI,S: 前端路由擋板不取代後端；讀取使用 managed 集合裁切
```

**已使用：P1、P2、P3。** `_snapshot()` 是明確的 Transfer Object Assembler，但也集中查詢、授權與序列化責任；建議分出 HostingQuery 與專用輸出 DTO，仍保留後端權限裁切，見 R5、R6。

### SEQ-10／PA-UC-10 申請公開報名

```mermaid
sequenceDiagram
    autonumber
    actor U as 有效會員
    participant UI as EventDetail
    participant A as HTTP Adapter／FastAPI
    participant S as Service
    participant D as domain.py
    participant DB as MySQL
    U->>UI: 確認報名／加入候補
    UI->>A: POST /api/events/id/registrations
    A->>S: apply(token, event_id)
    S->>DB: BEGIN；current(verified=True)
    S->>DB: SELECT event FOR UPDATE
    S->>D: event_status(event)
    D-->>S: 必須 OPEN
    S->>S: 要求 PUBLIC；本人不是 Owner／共辦
    S->>DB: 檢查同人同場無 ACTIVE 報名
    alt MANUAL
        S->>S: status=PENDING；不占名額
    else AUTO
        S->>DB: COUNT APPROVED ＋有效保留名額
        alt 占用小於 capacity
            S->>S: status=APPROVED
        else 已滿
            S->>S: status=WAITLISTED
        end
    end
    S->>DB: INSERT registration，保留原始 registered_at
    S->>DB: INSERT 本人及 Owner 通知；COMMIT
    S-->>UI: id 與 status
    UI->>A: GET state 刷新
    UI-->>U: 顯示核准／待審／候補與最新資料
    Note over S,DB: 重複、超時、越權或 SQL 失敗：回滾，不建立成功通知
```

**已使用：P1～P4。** Auto／Manual 目前在 `apply():241` 用條件式實作，尚無 Strategy 介面或可替換策略。這段規模尚小，無須為符合課堂名稱立即引入類別；若接入三種存取模式、人工加入與遞補，建議先抽容量政策與審核政策，見 R8。交易內同一活動列鎖是正確性基礎，不能因抽模式而把驗容量移到交易外。

### SEQ-11／PA-UC-11 人工審核

```mermaid
sequenceDiagram
    autonumber
    actor H as 主辦團隊
    participant UI as ManageEvent
    participant A as HTTP Adapter／FastAPI
    participant S as Service
    participant DB as MySQL
    H->>UI: 核准或拒絕待審者
    opt 拒絕
        UI->>UI: 原因須 1～500 字
    end
    UI->>A: POST registrations/id/review
    A->>S: review(token, id, decision, reason)
    S->>S: 驗 decision 與拒絕原因
    S->>DB: BEGIN；驗有效會員；找 event_id
    S->>DB: 鎖活動列
    S->>S: 驗主辦權與開始前 30 分鐘時窗
    S->>DB: SELECT registration FOR UPDATE
    S->>S: 必須仍為 PENDING
    alt 拒絕
        S->>S: status=REJECTED；保留原因
    else 核准
        S->>DB: 重查 APPROVED＋有效保留名額
        S->>S: 有容量 APPROVED；否則 WAITLISTED
    end
    S->>DB: 更新狀態、原因、reviewed_by、reviewed_at
    S->>DB: INSERT 報名者結果通知；COMMIT
    S-->>UI: status；成功後刷新 snapshot
    UI-->>H: 審核完成
    Note over S,DB: 報名截止不等於審核截止；重送同筆已處理申請回 409
```

**已使用：P1～P4。** `review()` 是具名使用案例方法，不是具 Command 介面與 `execute()` 的命令物件。核准容量分流與 `apply()` 重複；可抽相同容量決策函式／policy，避免未來修改一處漏改另一處。若未來需要佇列、批次、審計重播，再考慮 Command；不能把報名核准視為可任意 undo 的命令，因為可能已有後續業務事實。

### SEQ-12／PA-UC-12 本人報名與候補順位

```mermaid
sequenceDiagram
    autonumber
    actor U as 報名會員
    participant UI as Registrations
    participant A as App／Adapter／FastAPI
    participant S as Service
    participant DB as MySQL
    A->>S: snapshot(cookieToken)
    S->>DB: REPEATABLE READ；確認目前帳號
    S->>DB: 查可見 event_ids
    S->>DB: 查本人或 managed 場次報名
    S->>DB: 查可見活動 WAITLISTED，依 registered_at、registration_id 排序
    S->>S: 依活動計算 rank，只組裝授權報名資料
    S-->>A: registrations snapshot
    A-->>UI: Context 更新
    U->>UI: 開啟我的報名並選狀態
    UI->>UI: 僅篩 userId=本人；使用後端 rank
    UI-->>U: 核准／待審／候補／拒絕及原因
    Note over UI,DB: 目前 event_ids 先受可見性限制，下架活動的本人報名歷史會被排除
```

**已使用：P1、P2、P3。** rank 是讀取模型的計算結果，不是候補邀請物件，也不代表已實作自動遞補。資料不回傳他人候補名單，只回傳授權報名的 rank；這是值得保留的隱私邊界。建議讓本人歷史獨立查詢，見 R3。

### SEQ-13／PA-UC-13 通知列表與已讀

```mermaid
sequenceDiagram
    autonumber
    actor U as 有效會員
    participant UI as Notifications
    participant A as App／Adapter／FastAPI
    participant S as Service
    participant DB as MySQL
    A->>S: snapshot(cookieToken)
    S->>DB: SELECT notification WHERE user_id=本人，依建立時間排序
    S-->>UI: 經 Context 提供本人通知與 readAt
    U->>UI: 單筆或全部標已讀
    UI->>A: POST notifications/id/read 或 read-all
    A->>S: mark_read(token, notification_id)
    S->>DB: BEGIN；current(verified=True)
    S->>DB: UPDATE WHERE user_id=本人 AND read_at IS NULL，選擇性限制 id
    S->>DB: COMMIT
    S-->>UI: 經 API 回 ok
    UI->>A: GET state 刷新
    UI-->>U: 更新未讀數與已讀狀態
    Note over S,DB: 別人的通知 id 更新 0 筆；重複標記不覆寫首次 read_at
```

**已使用：P1～P4。** 站內通知用輪詢讀取，沒有應用層 Observer 訂閱機制；SQLAlchemy 的連線時區事件雖使用 callback，也不能拿來證明「報名通知採 Observer」。通知生成與讀取可以在架構上拆責任，但報名／編輯產生通知的寫入仍應共用原交易。

## 7. 對照兩份 PPT：哪些模式已用、哪些尚未成立

講義僅作模式結構的參考；其中課堂練習與示例不是本任務的實作指令。參照以原檔投影片順序編號（含封面），依 `.ppt` 文字物件與類別圖標籤讀取，未宣稱已逐頁渲染檢視。

- **參考 A**：`9_1_W567_Chapter 16 - Applying Patterns to State Diagram Editor (for複雜結構的商業物件).ppt`。第 7 張要求先找設計問題再套模式；第 10～13 張 Composite、第 16～21 張 Strategy、第 24 張 Iterator，第 26 張企業應用模式地圖。
- **參考 B**：`9_2_W567_Chapter 17 - Applying Patterns to Design a Persistence Framework(for靈活的後端資料處理).ppt`。第 6～14 張資料庫關切分離與 Bridge；第 15～18 張 Command；第 19～23 張 Template Method／Factory Method；第 25～33 張 Proxy；第 35 張 Prototype 討論；第 36 張整合圖，第 39 張模式地圖。

| 模式 | 對本專案的判定 | 理由／適用條件 |
| --- | --- | --- |
| Adapter | 已見，P1；Gmail 亦有供應商轉接責任 | 方法呼叫／資料／錯誤被轉換成不同介面。 |
| Facade | 有簡化入口效果；主要稱 Application Service 較準確 | route 委派 Service，但 Service 自身也做 SQL 與規則，不是單純包覆獨立子系統。 |
| Strategy | 業務層尚未形成 | Auto／Manual、SMTP／Gmail 都仍為條件分派；可在變體增加時抽共用合約。 |
| State | 未形成 | 狀態為字串與純函式推導，沒有 State 物件封裝各狀態行為。 |
| Composite | 未形成，也非目前必要 | 活動有分類／報名集合，不代表存在遞迴 whole-part 的統一 Component 介面。 |
| Iterator | 使用語言／函式庫遍歷；未自製領域 Iterator | Python for、SQLAlchemy result、JS map/filter 不足以證明本專案另設 GoF Iterator 類別結構。 |
| Bridge | 應用程式尚未形成 PPT 的持久化 Bridge | `Database.table()` 回 SQLAlchemy Table，Service 仍知道欄位、SQL、MySQL upsert；不是 DBMgr→DBAccessImpl 的領域存取合約。 |
| Command | 未形成 | API 方法及 outbox 資料列沒有被建模為共同 Command 介面下的命令物件。 |
| Template Method | 未形成 | 共用 helper 與 context manager 沒有基底流程＋子類 hook 的結構。 |
| Factory Method | 未形成 GoF 版本 | `create_app()`／`createRepository()` 是建立函式，沒有透過子類覆寫的產品建立 hook。 |
| Proxy | 未形成 PPT 的 Subject／Proxy／RealSubject 結構 | HTTP adapter 可作廣義遠端服務替身，但未具相同 Subject 合約；主要責任仍判為 Adapter。反向代理部署亦不等於程式採 GoF Proxy。 |
| Prototype／Singleton | 未見相關領域設計 | 未見 clone 原型建立物件；app 及 repository 的生命週期也不強制單例。 |
| Observer | 報名通知未形成 | 直接 SQL insert 並輪詢；沒有事件訂閱者協作。React／SQLAlchemy 的框架機制不作為自製領域模式證據。 |

### 7.1 如果要導入 Strategy，角色應如何落地

這是建議設計，**未出現在前述現況循序圖**。

| 角色 | 建議類別／函式 | 責任與限制 |
| --- | --- | --- |
| Context | RegistrationService | 維持交易、驗身分、活動列鎖、唯一性及資料寫入。 |
| 審核策略合約 | ApprovalPolicy.initial_status(context) | Manual 回 PENDING；Auto 委派名額判定；策略不自行 commit。 |
| 名額政策合約 | AdmissionPolicy.decide(occupancy, capacity) | Public／Private 回 APPROVED 或 WAITLISTED；Invitation-only 依需求不套容量，仍須先驗存取。 |
| 共用容量責任 | CapacityPolicy／容量決策函式 | apply 與 review 共用，讀取由同一 transaction 的 repository 提供；不可用前端 count 作核准依據。 |
| 持久化介面 | EventRepository／RegistrationRepository／NotificationRepository | 隱藏 Table、SQL 與 dialect；由同一 transaction／connection 組裝，跨 repository 不可各自 commit。 |

存取模式與審核模式是兩個不同維度，避免為每個組合建立一個巨大子類。PPT Bridge 可作持久化分離參考；若現在只有 MySQL，先建立小型領域 repository 就夠，不必先自造完整多資料庫框架。現在最有價值的是共用規則及交易邊界，並非增加模式數量。

## 8. 可維護性、擴展性與具體調整建議

優先序表示修整順序：P1 為會影響既定規則或下一階段整合的缺口，P2 為成長後的結構問題。不是宣稱目前公開主流程完全不可維護。

### R1／P1：FR-078 尚未撤銷待處理 Email 變更鏈

**證據與觸發：** `service.py:158～164` 重設時更新密碼、刪 Session、撤銷 password_reset，沒有更新 `email_verification.purpose='EMAIL_CHANGE'`。若資料庫已有待處理變更 Email 憑證，重設後仍不會被本方法撤銷。目前 Email 變更功能未接入，因此是跨功能整合缺口，不能宣稱已能走完整換信箱攻擊流程。

**建議：** 在同帳號列鎖與同一交易內使未完成 EMAIL_CHANGE 憑證過期／失效；未來 Email 正式切換也須撤銷 password_reset。拆 `verify_registration_email()` 與 `reset_password()`，共用小型 token repository，而非繼續擴增 `consume(reset=None)` 分支。不要假稱此為已採用 Template Method。

**驗證：** 預置變更鏈後重設，舊變更鏈不可用；非法密碼不撤銷仍有效憑證；重設與換 Email 並發只允許合法一致結果，帳號停權狀態保持。

### R2／P1：延後截止欠缺「原始且現任 Owner」的限制

**證據與觸發：** `service.py:210～212` 只檢查本人等於 `owner_id`、活動 OPEN、新截止較晚；未核對 `created_by`。若後續有接任 Owner，其即能延後截止，與 SRS BR-012 不符。schema 已區分 created_by 與 owner_id，但接任 API 尚未接入，屬接任整合前需修正的潛在越權。

**建議：** 抽 `EventAuthorization.can_extend_registration()`，同時核對原始身分、現任 Owner、OPEN、未到原截止及合法時間上限；前端只依後端回傳的能力提示入口，提交時仍重新驗證。使用授權 policy 即可，不需要 Proxy 類別層。

**驗證：** 原始且現任 Owner 成功；接任 Owner、共辦失敗；恰到原截止不能重開；開始前 90 分鐘的上限仍成立。

### R3／P1：本人報名歷史被公開活動可見性綁住

**證據與觸發：** `service.py:301～308` 先取可見 event_ids，之後才查 own_rows。活動被下架、刪除或變為對本人不可見時，即使 registration 還在，本人報名也不回傳；`Explore.jsx:619` 附近亦在找不到 event 時跳過。這造成「歷史留在資料庫」與「本人可查歷史」不一致。

**建議：** 建立本人報名查詢，先以本人身分選 registration，再關聯最小可揭露活動摘要；對受限或下架內容使用遮罩與狀態，不恢復公開詳情，也不把報名歷史當成所有活動內容的存取權。保留有效／拒絕／取消歷史的產品規則。

**驗證：** 他人的資料仍不可見；下架後本人能看歷史狀態與安全摘要；公開搜尋不洩漏下架內容；已拒絕後重新報名仍保留兩筆歷史。

### R4／P1：時間狀態、可用操作與到期結案分散

**證據與觸發：** `domain.py:188、204` 與 `domain.js:88、98` 各有狀態／時窗規則；`Registrations` 只把到期 PENDING／WAITLISTED 顯示為「已關閉」，未寫 closed_at／closed_result。狀態標籤推導不等於 FR-076 到期結案完成；該 FR 雖不在本次清單內，會影響後續流程一致性。

**建議：** 後端集中 EventPolicy 與 Clock，snapshot 提供 serverTime、effectiveStatus、allowedActions；前端保留倒數與顯示用途，不維護另一套授權真相。後續引入具冪等性的到期處理，在活動列鎖內寫明確結案結果。State 只有在每種狀態都有大量獨立行為時才值得引入，目前先集中純函式較合適。

**驗證：** 報名截止、開始前 30 分鐘、開始、結束的前一刻／恰好到點；跨日、非台灣瀏覽器時區；重跑到期工作不重複結案或通知。

### R5／P2：Service 同時承擔太多變更原因，資料庫仍與業務耦合

**證據與影響：** `service.py:38～337` 包含帳號、token、限流、Email queue、活動編輯、報名、審核、通知、公開查詢及 DTO 組裝；業務方法直接使用 SQLAlchemy Table，`rate()` 更使用 MySQL 專屬 upsert。`Database` 只包引擎、反射、資料表查找，尚未達成 PPT 第 17 章所述的完整關切分離。

**建議：** 先按 AuthService、EventService、RegistrationService、NotificationService 及 SnapshotQuery 拆責任，提取 EventAuthorization、CapacityPolicy；再把鎖定與查寫放進小型 repository。可用 Python Protocol／函式注入，不必建立抽象基底類樹。以 shared transaction 物件或共用 connection 維持一個使用案例一次 commit，避免各 repository 自行提交破壞原子性。

**驗證：** 原有並發搶最後名額、相同申請重送、審核重送、地點通知回滾測試全部維持；注入測試替身不需啟動真正寄信服務。不要把「拆檔完成」當成消除 SQL 耦合完成。

### R6／P2：全量 snapshot 加 15 秒輪詢的擴展瓶頸

**證據與觸發：** `App.jsx:229～232` 每 15 秒 refresh；`service.py:301～334` 無分頁載入全部可見活動、分類、候補、本人／主辦報名與通知；`domain.js:208` 只在瀏覽器篩選。組裝 events 時逐場掃 links／teams，增加集合交叉遍歷。資料量、主辦歷史或同時線上人數增加時，每次輪詢成本一起增加。

**建議：** 分成公開活動搜尋與分頁、單場詳情、本人報名、主辦名單、通知分頁／未讀數。分類 OR 以 EXISTS 或 DISTINCT 實作並保留其他條件 AND；排序保留穩定次排序。為單一回應仍需一致的人數／名單使用適當讀取交易；先改善查詢及輪詢範圍，再依需求考慮 SSE，不必為套 Observer 引入事件平台。

**驗證：** 固定資料量與併發數量測回應時間及 payload；分類多重命中仍一筆、分頁不重複漏項、角色裁切不退化。效能目標須另定，不預先聲稱已達某個 P95。

### R7／P2：寄信時持有資料庫交易與列鎖，重試缺少退避

**證據與觸發：** `mail.py:16～39` 在 `engine.begin()` 及 outbox 列鎖內呼叫 SMTP／Gmail；外部服務慢時占用 DB connection／交易。`main.py:28～34` 固定 5 秒輪詢，失敗累加至 20 次；缺少 next_attempt_at、退避與管理者重試入口。低流量可用，成長後慢速供應商會拖長資源占用。

**建議：** 保留 Transactional Outbox；以短交易領取工作，寫 processing lease／claim token 後提交，在交易外投遞，再憑 claim token 寫結果。租約過期要可復原，多 worker 不重複領取同一有效租約；加入退避、失敗終態與受控重試。需要更多供應商時注入 `MailTransport.send(message)` 的 SMTP／Gmail Adapter／Strategy。外部成功但本地落帳失敗仍可能重寄，要保留 at-least-once 的說明。

**驗證：** 慢速供應商不長持 DB 鎖；多 worker、領取後當機、投遞後當機、超過重試上限均能辨識；一般活動通知仍是站內資料，不能因此改寄 Email。

### R8／P2：模式擴增會放大條件分支與重複容量判斷

**證據與影響：** `apply():241～242` 與 `review():264～265` 重複容量分流；`event_values():184` 強制 PUBLIC。直接加入私人／邀請制的多層 if，容易把「存取資格」「審核方式」「是否計容量」混在一起，尤其 Invitation-only 應無容量／候補。未來編輯非 Public 活動若仍沿用 event_values，還有被覆寫成 PUBLIC 的風險；目前無此建立入口，不能描述成現行公開操作已會洩漏私人活動。

**建議：** 先共用純容量決策，按 7.1 分開 AccessPolicy、ApprovalPolicy 與 AdmissionPolicy；新增非公開編輯時要明確鎖定原 visibility，並驗證房間碼／邀請流程。新增策略只決策，不繞過帳號、時間及交易規則。現在兩分支本身不構成「必須改寫」的證據。

**驗證：** Public／Private／Invitation-only × Auto／Manual × 有位／滿額矩陣；主辦互斥、存取資格、發布後模式鎖定；兩個並行請求仍不得超額。

### R9／P2：分類及驗證規則存在前後端不同來源

**證據與觸發：** `domain.js:3～13` 固定九分類，後端 `save_event():197～205` 查 DB 的啟用狀態；後台未來新增／停用分類時，前端標籤與可選值可能落後。`domain.js` 及 `domain.py` 也各有欄位、時間與長度規則，修改時可能只改一邊；目前 EventEditor／AuthPage 主要依賴後端回傳 fields，舊 JS 驗證函式仍被測試使用。

**建議：** 由後端提供分類 id／名稱／啟用狀態，區分可選新分類與歷史標籤；輸入 schema／規則常數建立明確來源，前端只作即時提示，提交結果以後端為準。不要為小規則引入跨語言 RPC 框架；可用契約範例檢查關鍵邊界。

**驗證：** 新分類不用改前端即可顯示；停用分類不能新選、原活動保留標籤；Unicode 長度、日期與 90 分鐘界線的前後端結果一致。

### R10／P2：正式 HTTP 路徑與舊 mock 測試可能各自演進

**證據與影響：** `frontend/tests/flow-a.test.js:3` 載入 mock-repository；真正網站載入 `repository.js`。這組前端測試可以驗 domain／舊替身邏輯，無法證明 HTTP payload、Cookie、錯誤轉換與 snapshot 契約相容。後端整合測試已有搶最後一席、隱私及審核時窗等實質案例，可保留。

**建議：** 為正式 adapter 增加少量契約測試，並保留 UJ-1／UJ-2 的真實 HTTP 端到端成功與關鍵失敗路徑。測試替身以同一 DTO／方法契約建立，避免維護另一套完整業務實作；不必重寫所有既有測試。

**驗證：** POST／PUT payload 不帶 owner 或 computed count；登入 Cookie 正確；API 欄位錯誤映射正確；Manual 待審不占位、核准後本人及主辦畫面一致；正式 adapter 測試不意外呼叫外部 Gmail。

## 9. 分析與驗證紀錄

- 已逐段閱讀正式 React 入口、三個 page 模組、repository、前後端 domain、FastAPI routes、Service、Database、mail／Gmail、關聯 schema 與既有測試。
- 已讀取兩份本地 `.ppt` 的文字物件，依投影片清單及 persist 對應定位章節與頁次；只作參考材料，不執行附件內的課堂要求。
- 已將 23 項指定 FR 全數列入追溯表，13 個使用案例各有循序圖與現況模式說明；另含 2 張使用案例圖與 3 張泳道圖，共 18 張 Mermaid 圖。
- 本次為靜態分析及文件產出。未啟動應用、連線正式資料庫、寄送 Email，亦未重新執行原有應用測試。既有驗收紀錄僅作歷史參照。
- Mermaid 使用案例／泳道以 flowchart 近似表示；循序圖是真正的 sequenceDiagram。下列獨立 `.mmd` 檔與本文件程式碼區塊相同，可個別複製編輯；驗證範圍見圖檔目錄 README。

獨立 Mermaid 原始碼：[public-recruitment-diagrams](public-recruitment-diagrams/README.md)。
