# UC-01 建立與發布活動：實作循序圖與設計模式

分析日期：2026-11-04。依據目前工作區程式碼靜態追蹤；本次未執行整合測試，也未變更應用程式。

需求基線：[軟體需求分析文件 UC-01](軟體需求分析文件-活動報名與社交揪團平台.md#uc-01-建立與發布活動)。本文件補充實作視角，原 SRS 的需求敘述維持不變。

## 1. 實作範圍與程式入口

目前已實作 Public 活動的草稿、直接發布、草稿編輯後發布，以及發布後受限編輯。Auto／Manual 為可設定的審核方式。`event_values()` 將 `visibility` 固定為 `PUBLIC`，`EventInput` 也沒有存取模式及房間碼欄位，因此 UC-01 的 Private Room／Invitation-only 與房間碼查重尚未接入。資料表存在不能視為流程已完成。

| 責任 | 實際程式位置（行號） | 主要內容 |
| --- | --- | --- |
| 編輯頁與提交 | [Hosting.jsx](../../../code/frontend/src/pages/Hosting.jsx)，406、444、498、688 | `EventEditor` 維護表單；`save(false)` 儲存草稿、`save(true)` 發布 |
| HTTP 存取介面 | [repository.js](../../../code/frontend/src/repository.js)，2、52 | `createRepository()` 建立介面；`saveEvent()` 篩選可編輯欄位並選 POST／PUT |
| HTTP 路由與錯誤轉換 | [main.py](../../../code/backend/app/main.py)，50、69、151 | 請求防護、Pydantic 輸入驗證、Cookie 取得、委派服務、統一錯誤回覆 |
| 使用案例與交易 | [service.py](../../../code/backend/app/service.py)，42、170、174、193 | 驗證有效會員、主辦權限、活動列鎖、欄位驗證、更新與分類關聯寫入 |
| 輸入資料與業務規則 | [domain.py](../../../code/backend/app/domain.py)，57、89、104、141、188 | `EventWrite`／`EventInput`、欄位檢查、固定 Public、時間衍生狀態 |
| 資料庫連線與約束 | [db.py](../../../code/backend/app/db.py)，36；[schema.sql](../../../code/database/schema.sql)，178、283 | SQLAlchemy Core／MySQL；活動與分類關聯表、外鍵及 CHECK 約束 |
| 成功後重新讀取 | [App.jsx](../../../code/frontend/src/App.jsx)，208、342；[service.py](../../../code/backend/app/service.py)，289 | `refresh()` → `snapshot()` → `/api/state`，更新 Context 及畫面 |

實際網站由 `App.jsx:194` 載入 `repository.js`；`mock-repository.js` 為舊測試替身，不屬於本圖的執行路徑。

## 2. UML 循序圖：草稿與發布成功流程

下圖聚焦通過檢查的 Public 活動流程。`loop` 表示使用者可以先存草稿，再開啟編輯頁發布；每次提交都有獨立交易。也可以第一次就直接發布。

```mermaid
sequenceDiagram
    autonumber
    actor U as 有效會員／主辦團隊
    participant E as React EventEditor
    participant R as HTTP Adapter（repository.js）
    participant A as FastAPI（main.py）
    participant S as Service（service.py）
    participant D as domain.py
    participant DB as MySQL（經 SQLAlchemy Core）

    U->>E: 開啟建立或編輯頁，輸入活動資料
    Note over E,A: 前端 RequireMember 檢查登入與驗證；後端仍會重新檢查
    loop 每次儲存草稿或發布
        U->>E: 儲存草稿／發布活動
        E->>R: saveEvent(values, id, publish)
        R->>R: 只保留可編輯欄位
        alt 沒有活動 id
            R->>A: POST /api/events（values, publish）
        else 已有活動 id
            R->>A: PUT /api/events/{id}（values, publish）
        end
        A->>A: guard 檢查請求；驗證 EventWrite／EventInput
        A->>S: save_event(cookieToken, values, publish, event_id)
        S->>DB: BEGIN（engine.begin）
        S->>DB: current() 查 Session、ACTIVE 帳號及 Email 驗證
        DB-->>S: 有效會員
        opt 編輯既有活動
            S->>DB: event_locked()：SELECT 活動 FOR UPDATE
            DB-->>S: 活動資料及列鎖
        end
        S->>DB: 查詢啟用中的分類
        DB-->>S: 合法分類 ID
        opt 編輯既有活動
            S->>DB: host_ids() 查共同主辦關聯
            DB-->>S: 主辦團隊 ID
            S->>S: 檢查主辦權限與可編輯條件
        end
        S->>D: event_values(values, 是否須完整驗證, allowed)
        D->>D: 驗文字、分類、容量、選項與台灣時間先後
        D-->>S: data（visibility=PUBLIC）, categories
        alt 新活動或既有草稿首次發布
            S->>S: 驗報名截止晚於 now()
            S->>S: 設 published_at=now()、status=SCHEDULED
        else 儲存尚未發布的草稿
            Note over S,DB: 不設定 published_at；新資料 status 預設 DRAFT
        end
        alt 新活動
            S->>S: 產生 UUID
            S->>DB: INSERT event（含 owner_id、created_by）
        else 既有草稿
            S->>DB: UPDATE event；DELETE 舊 event_category
        end
        opt 有選擇分類
            S->>DB: INSERT event_category
        end
        S->>DB: COMMIT（退出交易區塊）
        S-->>A: event_id
        A-->>R: 201（建立）或 200（更新），回傳 id
        R-->>E: eventId
        E->>R: refresh() 呼叫 snapshot()
        R->>A: GET /api/state
        A->>S: snapshot(cookieToken)
        S->>DB: 在一致快照中查詢可見活動等資料
        DB-->>S: 資料列
        S->>D: event_status(event)
        D-->>S: DRAFT／SCHEDULED／OPEN 等衍生狀態
        S-->>A: 經權限裁切的 state
        A-->>R: 200 state
        R-->>E: 經 App.refresh 更新共享狀態
        E-->>U: 成功提示；導向工作台或活動詳情
    end
```

程式細節：

- **草稿與發布共用入口**：`save_event()` 的 `publish` 參數決定是否啟用完整必填檢查；草稿仍須有合法標題，已填的其他欄位也須合法。第一次 `POST` 可以直接帶 `publish=true`，此時不會先持久化一筆草稿。
- **原子寫入**：`event` 與 `event_category` 共用一個 `engine.begin()`。`return event_id` 仍會先退出 context manager、完成 commit，才把結果交回路由；中途發生例外則 rollback。
- **狀態分為儲存值與讀取結果**：首次發布一律寫入 `status="SCHEDULED"`；`/api/state` 再呼叫 `event_status()`，依後端目前時間推導 `SCHEDULED` 或 `OPEN` 等狀態。沒有在本流程中實作排程器定時把資料庫狀態改成 `OPEN`。
- **權限並非僅限 Owner**：現有檢查為 `user_id in host_ids(...)`，所以主辦與尚未解除的共同主辦都可能編輯／發布。不能從本程式推論已具備獨立的細項發布權限管理。
- **發布成功不寄信、不建立發布通知**：`save_event()` 的通知分支針對已發布活動的地點／地區異動，不在首次發布的成功路徑內。

## 3. UML 循序圖：驗證失敗與草稿保留

以下以「既有草稿發布時，欄位驗證失敗」為例。無權限、找不到活動及資料庫錯誤的回覆不同，見圖後說明。

```mermaid
sequenceDiagram
    autonumber
    actor U as 主辦團隊
    participant E as EventEditor
    participant R as HTTP Adapter
    participant A as FastAPI
    participant S as Service
    participant D as domain.py
    participant DB as MySQL

    U->>E: 提交發布既有草稿
    E->>R: saveEvent(values, id, true)
    R->>A: PUT /api/events/{id}
    A->>S: save_event(token, values, true, id)
    S->>DB: BEGIN；查有效會員、鎖草稿及查分類／權限
    DB-->>S: 查詢結果
    S->>D: event_values(values, true, allowed)
    D-->>S: 拋出 Problem（status=422, fields）
    S->>DB: ROLLBACK；釋放列鎖
    Note over S,DB: 原草稿及分類關聯保留；本次不發布
    S-->>A: 傳遞 Problem
    A-->>R: 422 JSON（message, fields）
    R-->>E: 拋出帶 fields／status 的 Error
    E->>E: setErrors、setError、聚焦錯誤欄位；解除 busy
    E-->>U: 保留表單輸入，顯示錯誤供修正
```

不同失敗階段必須區分：

- `guard` 或 Pydantic 驗證失敗：在進入 `save_event()` 前即回覆，尚未開啟上述寫入交易。`extra="forbid"` 也會拒絕未支援欄位。
- Session 無效／帳號停權：`current()` 查不到合格使用者，回覆 401；未驗證 Email 或非主辦團隊則回覆 403。找不到可用活動回覆 404。
- `event_values()` 欄位錯誤：回覆 422 與 `fields`；其他 `require()` 業務條件失敗通常回覆 400。
- DB 完整性約束錯誤：交易回滾，統一回覆 409；其他 SQLAlchemy 錯誤則回覆 503。
- 首次直接發布若失敗，沒有新增活動；前端表單保留，但不會自動另存草稿。已有草稿才有資料庫中的原草稿可保留。
- 寫入已提交後，若重新讀取 `/api/state` 失敗，不能視為寫入回滾；`App.refresh()` 會記錄連線錯誤。

UC-01 的房間碼衝突 E2 尚無對應程式分支，因此沒有畫入實作循序圖。

## 4. 發布後編輯的實際分支

`save_event()` 同時處理 FR-017，成功主圖為聚焦 UC-01 而未展開此分支。既有資料已發布時，後端會：

1. 仍先鎖活動列，檢查主辦身分與 `can_review()`；取消、下架或到簽到開始時間後不得編輯。
2. 強制完整欄位驗證，即使請求傳 `publish=false` 也不會降回草稿驗證。
3. 比對活動起迄、報名開始及審核方式，不同則拒絕。
4. 若變更報名截止，只允許現任 Owner 在 `OPEN` 期間延後。
5. 確認容量不低於已核准數與有效保留名額數。
6. 若地點／地區異動，在同一交易內為 PENDING、WAITLISTED、APPROVED 報名者寫入站內通知，再更新活動及分類關聯。

因此，SRS E3 的「已非草稿即拒絕」與目前共用 API 行為有差異：再次送出 `publish=true` 會進入受限編輯分支，並非一律拒絕。現有程式也沒有額外檢查「從草稿狀態轉為發布」的專用版本條件；`FOR UPDATE` 負責序列化活動列操作。

## 5. 程式中可辨識的 design patterns

下列判定依責任與呼叫方式，而非僅依檔名。GoF 物件設計模式、企業應用模式與一般設計手法分開標示。

| 模式／手法 | 類別 | 程式證據 | 在 UC-01 的作用 |
| --- | --- | --- | --- |
| **Adapter（轉接器）** | GoF；函式／物件介面形式 | `repository.js:52` 的 `saveEvent(values, id, publish)` 轉為 POST／PUT、JSON payload，並將 HTTP 錯誤轉成前端 Error | 將 UI 所需的操作介面轉接到遠端 HTTP API，頁面無須處理 URL、Cookie、狀態碼與 JSON |
| **Facade（外觀）** | GoF；同一模組的另一個角色 | `repository.js:3` 的 `request()` 封裝 fetch、header、timeout、JSON 解碼與錯誤；對外僅提供 `saveEvent()` 等方法 | 向 UI 提供較簡單的遠端服務入口；這與 Adapter 是同一段封裝的兩種責任視角，不是兩套獨立物件結構 |
| **Service Layer（服務層）** | 企業應用架構模式 | `main.py:151`／`155` 委派 `Service.save_event()`；`service.py:193` 集中操作流程 | 路由處理 HTTP，服務層統籌權限、交易、驗證與寫入；避免將使用案例塞進頁面或路由 |
| **Transaction Script（交易腳本）** | 企業應用的業務邏輯模式 | `service.py:193–230` 以一支程序依序查身分、鎖資料、驗證、寫活動與分類 | 用程序式流程完成一次儲存／發布，並用單一 DB 交易維持一致性；沒有由 Event 領域物件自行協作完成發布 |
| **DTO（Data Transfer Object）** | 資料傳輸模式 | `domain.py:89` 的 `EventInput`、`:104` 的 `EventWrite`；`repository.js:54` 的欄位白名單 | 明確定義跨前後端傳輸資料及型別；排除 owner、統計人數等伺服器管理欄位 |
| **Dependency Injection（依賴注入）** | 設計手法，非 GoF | `main.py:25–26` 建立 `Database` 後傳入 `Service(db, settings)`；`service.py:39` 接收依賴；`App.jsx:342` 以 Context 提供 api | 在組裝處提供資料庫／設定或前端 API 依賴，減少使用者端元件自行建立底層資源的需要。後端是手動建構式注入，沒有使用 FastAPI `Depends` |
| **Application Factory（應用程式工廠）** | 建立應用的慣用手法，非 GoF Factory Method | `main.py:22` 的 `create_app(settings=None)`；`repository.js:2` 的 `createRepository()` 為一般工廠函式 | 集中建立設定、DB、Service、路由及應用程式；前端集中建立 API 介面物件 |

補充界線：

- **Repository**：前端雖名為 `createRepository()`，更精確的角色是 HTTP Adapter／Remote Facade，具有 Repository 風格的資料存取入口。後端 `Service` 直接寫 SQLAlchemy Core 查詢，`Database.table()` 僅提供表 metadata；目前沒有獨立的 `EventRepository` 集合抽象。
- **State Pattern**：`event_status()` 使用條件判斷推導狀態，沒有 `DraftState`、`OpenState` 等物件及行為委派，不能將狀態字串視為 GoF State Pattern。
- **Strategy Pattern**：UC-01 的 `publish`、`AUTO`／`MANUAL` 只是參數／資料值；沒有可替換的策略介面與策略實作。
- **Observer Pattern**：本流程透過明確呼叫 `refresh()` 更新狀態；發布後地點通知也是直接呼叫 `notify()` 寫入 DB，沒有領域事件訂閱／發布機制。React Context 的狀態傳遞不應直接當成自行實作的 Observer。
- **Unit of Work**：此處使用 `engine.begin()` 管理 DB 交易；沒有自建工作單元或 ORM Session 追蹤實體變更。可描述交易邊界，不宜另宣稱已實作完整 Unit of Work 模式。
- **MVC**：整體具分層與關注點分離，但目前更適合描述為 React UI → HTTP 路由 → Service／domain → SQLAlchemy Core；不必強制把所有部分套成傳統 MVC。

## 6. 現有驗證證據

[test_api.py](../../../code/backend/tests/test_api.py) 的 `test_drafts_edit_constraints_and_location_notification`（194 行）涵蓋草稿建立、訪客不可見、草稿發布、地點更新通知與發布後拒絕修改審核方式。

[第一週驗收紀錄](../../../deploy/app/WEEK-ONE-ACCEPTANCE.md) 記錄 2026-11-02 操作草稿後發布、公開活動及多分類等結果，也明列 Private Room／Invitation-only 與房間碼未完成。這是既有紀錄，本次靜態分析未重新執行或擴張其驗收結論。
