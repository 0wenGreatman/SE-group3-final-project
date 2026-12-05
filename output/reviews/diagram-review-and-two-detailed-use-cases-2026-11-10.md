# 分析圖檢查、兩個 Detailed Use Case 與後續循序圖規格

> **2026-11-11 團隊決議：** 新版主文改選 UC-02、UC-05；本檔的 UC-01／UC-02 為先前建議。最新詳細案例與圖表規格見[團隊選定方案](selected-use-cases-UC02-UC05-2026-11-11.md)。

日期：2026-11-10（Asia/Taipei）。程式碼快照：`e0616867a087e0bde04572014717bbd6e51fac6c`。

本次是新版 DOCX 製作前的圖模型檢查與內容準備；未修改原 SRS、PDF、圖檔、資料庫或應用程式，也尚未產製 DOCX 或新版圖像。下列兩份詳細案例是供新版文件採用的草稿，不是功能驗收完成聲明。

## 1. 檢查結論

**四類圖都需要更新，但更新範圍不同。** 使用案例圖保留完整需求架構並修正角色及範圍；泳道圖需重畫控制流程；資料模型沿用新版邏輯模型及現行 schema 作局部校正與重排；循序圖則依選定的兩個詳細案例重繪。

需求圖描述產品應有行為；實作循序圖依現行正式程式繪製。尚未完成的需求需在圖旁或對照表標示，不能為了與程式一致而刪除需求，也不能把待實作的角色／策略物件畫成現有程式。

| 圖類 | 判斷 | 具體更新 |
| --- | --- | --- |
| 使用案例圖 | 保留模組、修正後重繪 | 沿用帳號、活動、報名、調查、簽到、治理等完整範圍，補 FR-078；修正「有效會員可建立活動」與有權主辦成員操作既有草稿的角色關聯，內部驗證改成規則註記。既有 Public 子圖須標明是局部視角。 |
| 泳道版流程圖 | 重新繪製 | 採真正的角色責任分區及決策節點，依兩個選定案例各一張。Auto 不經人工審核；APPROVED 不經候補；REJECTED 有終點；Manual 等待與後續審核分段；錯誤返回點要清楚。 |
| 資料模型 | 以新版模型局部修正並重新輸出 | 舊 PDF 的主辦角色模型需更新；保留 28 個業務實體框架，校正共辦／Owner、草稿可無分類、重設憑證及關閉結果。主文放邏輯 ER 總覽及兩案相關投影，實體 SQL 細節另列資料字典／附錄。 |
| 循序圖 | 依兩個 Detailed UC 重繪 | UC-01 一張，UC-02 一張分申請與後續審核兩階段；清楚畫 UI、HTTP Adapter、API、Service、規則與資料庫，加入替代／錯誤片段、交易提交及對應的模式說明。其他案例留簡述及必要狀態圖。 |

## 2. 具體檢查依據

### 2.1 使用案例圖

- 原 PDF 實體第 21 頁、SRS Markdown 約 1081 行把「建立與發布活動」主要連到 Owner。有效會員在建立前未必已是任何活動的 Owner；應連到有效會員，既有草稿另註操作授權。若具權共辦可發布既有草稿，也須在說明中區分。
- SRS 帳號圖的 Email 服務只關聯忘記密碼；註冊驗證及更換 Email 也會協作寄信。重畫時補協作關係或把帳號流程拆得更明確（SRS 1053 行；`service.py:86、107、148`、`account.py:42`）。
- 「驗證身分與授權」「驗證窗口及唯一性」是系統對請求的內部責任，宜寫為共用規則／約束；不作使用者獨立發動的業務目標（SRS 1039、1135、1169 行）。
- 既有圖未使用 `include`／`extend`，此次未發現這兩種箭頭方向錯誤；新版也不能用它們表示單純先後順序。登入可列前置／替代流程，不必因為每次驗身分就畫成每次重新登入。
- 11/04、11/05 的實作分析仍記載 Public-only、無房碼，以及舊通知刷新方式；必須更新或保留為歷史快照，不直接合併成現況（`uc-01-implementation-sequence.md:9`、`public-recruitment-use-cases-and-design-analysis.md:13`）。

### 2.2 泳道與活動狀態

- 已視覺檢查原 PDF 實體第 31 頁：**PDF 本身已有會員／系統／主辦團隊泳道欄**，問題在控制流程。Auto／Manual 後都接人工審核，容量結果後都接發遞補邀請，將不同路徑串成必經步驟；SRS 1496～1516 行同樣需要修正。
- UC-02 應有審核模式、存取模式、容量／候補、是否到截止等決策；人工拒絕結束，核准才進入正式參與或候補結果。進入候補不代表已取得正式名額。
- 申請及審核是不同時間的互動。一般申請要求仍為 OPEN；人工審核可在一般報名已截止後繼續，最晚到活動開始前 30 分鐘。SRS UC-02 E3 原句把兩者寫在一起，應拆開（SRS 1293 行；`service.py:605、637`）。
- 現有狀態圖只畫 `TAKEN_DOWN → OPEN`，雖附註可以按原時間復開，圖本身仍宜展開成 SCHEDULED／OPEN／CLOSED／CHECKIN_OPEN／ONGOING 的判定，且保留提前截止及不得復活過期資格（SRS 1541 行）。
- 狀態圖可描述合法業務階段；現況 `event_status()` 是後端讀取時計算時間衍生狀態，不能在實作圖中誤畫成已部署的排程器或 GoF State 物件（`domain.py:244`）。

### 2.3 資料模型

- 原 PDF 實體第 33 頁把 `EVENT_ORGANIZER` 當現任角色關聯，含 Owner，活動對團隊標 1～5。現行設計的唯一現任 Owner 在 `EVENT.owner_id`、原始建立者在 `EVENT.created_by`；`EVENT_ORGANIZER` 只記共辦及指派／移除歷史，最多四位在任共辦。舊圖這一區需重畫（SRS 1904、2016 行；`schema.sql:178、234`）。
- 「最多四位」限制的是**在任共辦**，不是該活動累積的歷史關聯列數；歷史可多筆。ERD 的關聯可用 0..*，再加 `removed_at IS NULL` 時最多四位的約束，不能把歷史表總數直接限制成四。
- 新版 ER 將活動必有一筆以上分類（`EVENT ||--|{ EVENT_CATEGORY`），但 G09 允許僅名稱存草稿。應改成草稿可 0、發布須 1～3 個不同分類的條件式約束；ER 基礎關聯表示 0..*，數量上限與狀態條件另註（SRS 1602、1916 行；`domain.py:185`）。
- 應保留「同活動同會員可有多筆歷史、最多一筆有效報名」；不能為避免重複而把 `(event_id,user_id)` 加成永久唯一。APPROVED 加有效保留名額不超容量，也須另註跨資料一致性約束（`schema.sql:347`、`service.py:535`）。
- 最新模型已含 `PASSWORD_RESET` 等後續新增內容；PDF 舊六投影不足以代表最新模型。補充字典中的活動名稱／地點、審核／關閉結果、通知內文等欄位，但總圖不必擠進所有 SQL 欄位（`system-er-model.md`、`code/database/README.md:7`）。
- 靜態核對目前 `schema.sql` 為 28 張業務表、61 個 FK；`db.py` 另定義 6 張 `api_*` 技術表（session、固定限流、rolling gate、rolling attempt、mail outbox、migration）。技術表可置實體模型附錄；主文邏輯模型維持業務焦點。這是原始碼檢查，未連線證實線上 schema。
- 有 `FAVORITE`／`WAITLIST_OFFER`／`REPORT` 等實體仍不代表操作已完成，模型與功能追溯表需一起讀。

### 2.4 循序圖

- 原 PDF 實體第 44 頁及 SRS 2226～2228 行的邏輯圖沒有明示報名變更與通知共同交易；新版依現有 `apply()`／`review()`，將資料及站內通知 INSERT 放在同一交易內，commit 後才回應。
- 不把前端 `repository.js` 與 FastAPI 合併成同一生命線；介面適配發生在前端，後端路由及服務是另外的責任。`domain.py` 是規則函式模組，不虛構成不存在的領域實體物件。
- 舊 `seq-10.mmd` 的「要求 PUBLIC」只可代表當時公開子案例；整體 UC-02 必須補私人房碼存取與指定邀請本人接受、每份邀請使用檢查，以及 Invitation-only 無容量／候補分支。
- 既有 FIFO 候補優先與 FR-076 截止結案尚有實作缺口。需求註記保留這些規則，實作主線不假裝已有處理器；詳見[前次需求比對](requirements-code-comparison-2026-11-10.md)。
- 先儲存草稿與直接發布均可；首次提交失敗只保留尚在畫面的表單，只有先前成功暫存過的草稿才有資料庫原值可保留。發布與已發布編輯共用 API 的重送差異，列為下述 UC-01 E5 待修正。

## 3. 選定的兩個 Use Case

| 案例 | 選擇價值 | 範圍界線 |
| --- | --- | --- |
| **UC-01 建立與發布活動** | 是平台供給端的起點，涵蓋草稿、三種存取模式、資料驗證、分類／房碼約束、角色及時間狀態，且有正式程式可追溯。 | 建立、暫存、首次發布。已發布一般編輯、取消、共辦任命及再辦一次保留為其他案例。 |
| **UC-02 申請報名與人工審核** | 是參與端核心價值，串起會員與主辦兩方，最能呈現 Auto／Manual、存取資格、容量、候補、公平性、交易與通知。 | 申請及其後續人工決定；發遞補邀請、取消申請與簽到留為相關案例，不全部塞進本案。 |

沿用 SRS 原編號 UC-01／UC-02，與 11/05 分析的 `PA-UC-*` 不同。其他案例仍保留在總表及使用案例圖；「挑兩個詳述」不等於從完整需求刪除其他案例。

這兩案能連成「主辦發布招募 → 會員報名 → 主辦處理 → 雙方確認結果」的完整核心旅程，已有較完整實作證據，也能具體說明已發現的需求差異。

## 4. Detailed Use Case：UC-01 建立與發布活動

| 項目 | 詳細內容 |
| --- | --- |
| 層級／範圍 | 使用者目標；活動建立至首次發布。 |
| 主要角色 | 有效會員；操作既有草稿時須具該活動發布權。 |
| 協作角色 | 同場其他有權主辦成員；指定名單活動的受邀會員為發布通知接收者。 |
| 利害關係 | 建立者希望資訊正確且可續編；參與者希望已發布資訊可依合法存取條件取得；平台需保存唯一身分與合法時間。 |
| 前置條件 | 操作者登入、Email 已驗證、帳號未停權。使用既有草稿時，草稿存在、未刪且操作者有權。新建者不需事先已是 Owner。 |
| 觸發 | 操作者開啟建立活動或既有草稿，選擇儲存／發布。 |
| 成功保證 | 以唯一活動 ID 發布，依後端當下時間顯示 SCHEDULED／OPEN；存取／審核模式、活動起訖與報名開始依規則鎖定；相關分類、房碼與首次發布邀請通知一致寫入。 |
| 最低保證 | 無非法或半套發布、無重複配置房碼；既有草稿失敗時保持原已提交狀態，首次新建失敗不承諾已有持久化草稿。 |
| 需求追溯 | FR-003、012～016、023；相關邀請 FR-027；BR-005、009、012、014；FORM F09、G07、G09。 |

### 主成功流程

1. 有效會員開啟新活動表單，或有權主辦成員開啟既有草稿。
2. 操作者填寫名稱、介紹、地區／地點、活動類型、1～3 個分類、活動及報名起迄，選存取與審核模式。
3. 系統依選定模式提示適用資料：Public／Private Room 設合法容量；Private Room 設六位未用過房碼；Invitation-only 不設容量，指定邀請依相關案例管理。
4. 操作者檢視發布預覽並確認首次發布。
5. 系統在後端重新驗帳號與權限；既有草稿再驗存在及狀態，取得一致的活動資料。
6. 系統驗全部發布必填、分類資格、時間關係及模式規則。時間採 Asia/Taipei，報名結束須晚於目前、且不晚於活動開始前 90 分鐘；報名開始早於報名結束、活動結束晚於開始。
7. 系統一致保存活動／分類、適用房碼及發布時間；已有的草稿指定邀請在首次發布時建立站內通知，其他模式不憑空產生發布成功廣播。
8. 系統完成提交，再回傳活動 ID；依後端時間呈現 SCHEDULED 或 OPEN，操作者看到成功及有權取得的活動內容。

### 替代與例外流程

| 編號／接續點 | 情況與處理 | 結果 |
| --- | --- | --- |
| A1／2～4 | 操作者先儲存草稿。最低只要求合法名稱；其他已填欄位仍驗格式，未填的發布欄位可留空。 | 成功保存 DRAFT，可日後續編，再由步驟1進入。 |
| A2／1～4 | 新活動第一次即直接發布。 | 本次成功交易直接建立已發布活動，不必先發另一請求存草稿。 |
| A3／3 | 三種存取及 Auto／Manual 交叉設定。 | 審核方式與存取模式獨立；模式特有資料另驗，發布後鎖定。 |
| E1／5 | 未登入／未驗證／停權、非有權主辦、草稿不存在或已刪。 | 拒絕，不建立發布結果，不揭露無權內容。 |
| E2／6 | 必填、分類、時間或容量不合法；報名截止已到。 | 顯示具體欄位錯誤，讓操作者修正；不部分寫入。 |
| E3／6～7 | 房碼已在活動／調查或歷史配置使用，或同時被另一交易取得。 | 整體失敗，要求換碼，保持舊已提交資料。 |
| E4／7 | SQL、分類關聯、房碼或通知寫入失敗。 | 全部回滾，不顯示發布成功；成功後讀取失敗則提示重試讀取，不能因此宣告剛才交易已回滾。 |
| E5／5 | 另一主辦已先發布，舊畫面又提交「首次發布」。 | 需求規格應拒絕舊的發布意圖並要求重讀；**現況共用 API 會轉入已發布編輯分支**，須標示待對齊，不能寫成已具版本衝突保護。 |

### 補充規則與驗收案例

- `registration_start_at < registration_end_at <= start_at − 90分鐘 < start_at < end_at`；跨日合法，發布後不因零報名解鎖時間及模式。
- 草稿成功儲存、直接發布、既有草稿發布均須涵蓋；只名稱草稿／完整發布的必填規則不同。
- 1／3 分類成功、0／4 分類發布失敗；私人房碼前導0保留、歷史重用及並行配置失敗；三存取模式發布與檢視資格一致。
- 驗證發布失敗不留下部分分類／房碼／通知；不得聲稱「首次新建失敗也已有可恢復的資料庫草稿」。
- 現況來源：`Hosting.jsx:835、878`、`repository.js:saveEvent`、`main.py:176`、`service.py:554`、`domain.py:185`。E5是已確認的規格／實作差異，不新增已實作的 optimistic locking 宣告。

## 5. Detailed Use Case：UC-02 申請報名與人工審核

| 項目 | 詳細內容 |
| --- | --- |
| 層級／範圍 | 使用者目標；提交活動報名至取得初始結果，Manual 時包括後續主辦決定。 |
| 主要角色 | 申請報名的有效會員。 |
| 協作角色 | 有權 Owner／共同主辦；雙方可接收合法站內通知。 |
| 利害關係 | 申請者要知道資格及結果；主辦要在合法時間審核；既有候補要保有公平順位；平台需防重複及超額。 |
| 申請前置 | 活動已發布且為 OPEN，未到實際報名截止；會員已登入驗證、未停權、有存取資格，非主辦團隊且無同場有效重複報名。 |
| 審核前置 | 活動合法且現在早於開始前30分鐘；主辦具權限；報名仍為 PENDING。**不要求當時仍 OPEN**。 |
| 觸發 | 會員確認報名；Manual 分支後續由主辦開啟待審申請決定核准或拒絕。 |
| 初始成功保證 | 本人得到唯一有效申請與 PENDING／APPROVED／WAITLISTED 結果；新報名通知與狀態共同提交。 |
| Manual 決定保證 | 審核結果為 APPROVED／WAITLISTED／REJECTED，保存審核者、時間及適用原因，報名者收到一致結果通知。待審不是正式加入。 |
| 最低保證 | 失敗不部分占位、不重複建立有效報名、不建立不存在成功結果的通知；已核准加有效保留不得超容量。 |
| 需求追溯 | FR-003、026～038、040～042、062～063、076；BR-001、006、008、019～021、038。FR-036／071～072 的發邀生命週期由相關案例詳述。 |

### 主成功流程：公開或私人活動，Manual 申請後核准且有合法可分配名額

1. 會員取得活動合法存取資格、查看活動資訊，確認提交報名。
2. 系統以後端時間驗證帳號、存取、OPEN、截止、非主辦及無有效重複報名；取得活動一致資料。
3. 系統判斷 Manual，保存本次原始報名時間並建立 PENDING；待審不占正式名額。
4. 系統與報名同次提交本人及 Owner 的新報名通知，回傳待審結果；會員可查看自己的狀態。
5. 其後有權主辦成員開啟待審名單，選擇核准。
6. 系統在**另一次請求與交易**重新驗主辦、活動可操作、現在早於簽到開始，且該報名仍為 PENDING。
7. 系統重驗可用容量、有效保留及合格候補公平性，再決定是否可核准；本路徑具合法名額，轉 APPROVED。
8. 系統同次保存結果、審核者及時間，建立報名者結果通知後完成提交。
9. 主辦與申請者各讀取有權資料，看到一致核准結果；此時才是正式加入，並非步驟3就取得名額。

### 替代與例外流程

| 編號／接續點 | 情況與處理 | 結果 |
| --- | --- | --- |
| A1／3 | Auto 且 Public／Private Room 有合法可分配名額。 | 本次直接 APPROVED，保存報名與通知，不等待人工審核。 |
| A2／3、7 | 有容量上限但無可分配名額。 | Auto 申請或 Manual 審核通過時成 WAITLISTED；顯示原報名時間順位，尚非正式加入。 |
| A3／1～3、7 | Invitation-only，受邀本人已接受一份尚未用於既有申請的有效指定邀請。 | Auto 直接 APPROVED；Manual 先PENDING，人工核准直接APPROVED，不執行容量／候補。 |
| A4／1 | Private Room。 | 正確房碼僅取得合法存取；仍須另行申請，不能把輸碼當核准。 |
| A5／5～8 | 主辦選擇拒絕並提供合法原因。 | REJECTED，留原因、審核者及時間；通知本人，不占名額。 |
| A6／5～6 | 一般報名已截止，但未到開始前30分鐘。 | 不接受新一般報名；現有PENDING仍可合法審核。 |
| E1／2 | 未驗證／停權、無存取、錯受邀帳號、主辦自報或非OPEN。 | 拒絕；不新建有效報名或成功通知。 |
| E2／2～4 | 同一會員重複或並行提交；多人競逐最後一席。 | 只允許一筆有效本人報名；序列化活動分配並防超額，後來者依模式處理。 |
| E3／6～8 | 已非PENDING、主辦失權、到簽到起點、活動取消／下架。 | 拒絕審核，不覆寫先完成的結果。 |
| E4／4、8 | 報名、結果或通知寫入失敗。 | 該次交易全部回滾；前一階段成功的PENDING不因後續審核失敗被刪除。 |
| E5／7 | 自動遞補期間已有較早合格候補，主辦新增容量或核准較後待審者。 | 須先依候補／保留規則分配；**現況只查核准加保留數，尚缺此優先處理**。 |
| E6／6及相關截止處理 | 到開始前30分鐘，仍有未完成PENDING／WAITLISTED。 | 依FR-076顯示不可操作並保存關閉結果，採一次結案；**現況只阻擋審核及顯示關閉，未完整持久化結案**。 |

### 補充規則與驗收案例

- 申請截止 `now >= 實際報名截止` 即拒絕新一般申請；人工審核截止 `now >= start_at − 30分鐘` 即拒絕，兩者分開驗。
- 本人有效報名唯一；拒絕／取消歷史保留。指定邀請撤銷後本人歷史裁切問題見前次需求比對，不能用刪除歷史處理存取撤銷。
- 名額驗證須涵蓋並行申請／核准／容量變更；有效保留不是第二份正式占位。既有合格候補不得因新增容量被新加入者越過。
- 驗 Auto／Manual × 三種存取模式、錯帳號轉傳、重複送出、最後一席、一般截止前後／簽到起點、審核拒絕原因、交易通知一致及E5／E6待補規則。
- 現況來源：`service.py:535、600、625、682`、`domain.py:244、267`、`main.py:219、223`、`Explore.jsx`、`Hosting.jsx`。

## 6. 後續循序圖的具體畫法

### SD-UC01：建立與發布

- 生命線：有效會員／有權主辦、EventEditor、HTTP Adapter、FastAPI、Service、規則函式、MySQL。
- 分支：`alt` 暫存／首次發布；`alt` 新建／既有草稿；`opt` 私人房碼；`opt` 指定名單草稿邀請首次通知；格式／唯一競爭／無權限使用 `alt` 失敗回傳。
- 已有草稿時先鎖活動，再驗權限／狀態；新建活動不畫對不存在活動列的鎖。
- 活動、分類、房碼、適用通知同交易；commit後回應，再讀snapshot。讀取時用`event_status()`顯示時間衍生狀態。
- UC01步驟4～8可對應既有`saveEvent()`、`save_event()`、`event_values()`，不另虛構`EventRepository`／`PublicationFactory`類別。E5在圖旁標需求與現況差異。

### SD-UC02：申請與後續人工審核

- 生命線：申請者、EventDetail、主辦者、ManageEvent、HTTP Adapter、FastAPI、Service、規則函式、MySQL。可按頁幅把畫面責任壓成兩個Boundary，保留Adapter與API分離。
- 第一階段：`apply()`；`alt` Auto／Manual，Auto再分三種模式與適用容量。寫報名、本人及Owner新報名通知後commit，結束本次互動。
- 第二階段：以「主辦稍後另一次操作」分隔，不畫第一階段交易一路等待人工。`review()`另begin，先鎖活動再鎖報名；`alt` 核准／拒絕，核准再分容量適用與結果。寫審核及本人通知後commit。
- 以`alt`呈現401／403／404／409／422等類型所對應的失敗語意即可，實際HTTP狀態依當前路由與錯誤處理核對，不只靠前端按鈕禁用。
- FIFO優先及FR-076結案以明確「需求待補」註記或獨立需求片段表達，不加上目前不存在的排程器、策略類別或事件匯流排。

主文因此是**兩個 Detailed UC、兩張泳道圖、兩張循序圖**；UC-02循序圖含兩次互動。若版面需分頁，可把UC-02拆為(a)申請、(b)審核子圖，仍屬同一Detailed UC。其他既有循序圖可留附錄，不與主文兩案混淆。

## 7. Design Pattern 的判讀與說明方式

以下是根據原始碼協作結構的判讀；GoF模式與企業應用模式分列，不能把所有項目都說成GoF 23種。

| 模式／分類 | 兩個案例的對應 | 後續圖中如何呈現 | 現況判斷 |
| --- | --- | --- | --- |
| **Adapter／GoF結構型** | `repository.js`把畫面所需`saveEvent`／`apply`／`review`方法，轉成HTTP URL、payload、Cookie及錯誤；React是client。 | 獨立`HTTP Adapter`生命線及請求／錯誤轉換。 | 已有函式式介面適配；不宣稱存在GoF範例中的繼承類別。 |
| **Service Layer／企業應用模式** | FastAPI委派`Service.save_event`／`apply`／`review`，服務協調權限、規則、SQL與結果。 | API到Service的呼叫與服務內協調。 | 已有。服務很大不代表應另加未實作的微服務。 |
| **Transaction Script／企業應用領域邏輯模式** | 每個Service程序完成一個請求的驗證及寫入；`engine.begin()`界定原子交易。 | 各次請求分別BEGIN／COMMIT／ROLLBACK，通知寫入在內。 | 已有此程序式組織；不是自製Unit of Work或ORM dirty tracking。 |
| **DTO／企業應用資料傳輸模式** | `EventWrite`／`EventInput`／`ReviewInput`及裁切後輸出。 | 訊息參數或圖旁資料契約表；不需把每份DTO都畫生命線。 | 已有，補助說明，不當成本案核心GoF模式。 |
| **Strategy／GoF行為型** | 可考慮未來以可替換的Auto／Manual報名政策物件管理初始決策。 | 只有後續真的採此設計時，另畫Context／Strategy協作並標「設計提案」。 | **尚未實作**；目前`if`分支不能直接宣稱Strategy。此次不為繪圖更動架構。 |

Adapter的介面轉換判準依GoF作者的[原書摘錄](https://www.informit.com/articles/article.aspx?p=1398600&seqNum=2)；Service Layer協調應用操作與Transaction Script按請求程序組織邏輯，分別依[Service Layer](https://martinfowler.com/eaaCatalog/serviceLayer.html)與[Transaction Script](https://martinfowler.com/eaaCatalog/transactionScript.html)原始模式目錄。上表對本專案的對應是本次根據程式的分析。

不選作已實作模式的例子：

- `repository.js`名稱不等於領域Repository；目前後端Service直接構造SQLAlchemy Core查詢，沒有領域物件集合式的獨立資料存取抽象，判準見[Repository](https://martinfowler.com/eaaCatalog/repository.html)。
- 有站內通知不等於Observer；目前是同交易直接INSERT通知、畫面輪詢，沒有本案的訂閱者協作。
- `createRepository()`是建立介面的函式，不憑名稱判成Factory Method；`event_status()`也不因有狀態列舉就成為State Pattern。
- 帳號寄信有Transactional Outbox，但本次兩案的站內通知不透過Email outbox；不為了列更多模式把Gmail／寄信worker硬放進這兩案。

若課程只接受GoF 23種，主文可據實列Adapter，並清楚把Service Layer、Transaction Script、DTO放在「架構／企業應用模式」。不同案例可共用同一模式，無需勉強各湊一套未實作的模式。

## 8. 後續文件交付規則與本次驗證

- 每張圖標版本、日期、需求或實作視角、對應UC／FR，生命線名稱需對上實際程式或明標邏輯責任。
- Detailed UC步驟與循序訊息建立對照；分支guard、狀態、交易及錯誤後置條件在文字與圖一致。
- 圖保留可編輯來源，文件嵌入清晰向量或高解析圖。DOCX文字可編輯，不因此宣稱嵌入圖片就是Word原生可拆解圖形。
- 本次閱讀PDF完整相關文字並實際渲染／檢視實體21、31、33、44頁，核對新版SRS、舊`.mmd`、正式前後端與SQL；靜態核對28業務表／61FK及6技術表。
- 本次未新增圖碼或執行Mermaid／UML renderer，也未重新執行應用測試、連線正式服務或驗收上述待補規則。重繪後需另做語法解析、可讀性、箭頭方向及版面檢查。

## 9. 來源

- [原需求PDF 1.0](../pdf/軟體需求分析文件-活動報名與社交揪團平台.pdf)：頁碼均採閱讀器實體頁。
- [SRS Markdown 1.1](../../_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md)。
- [舊公開招募實作分析](../../_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/public-recruitment-use-cases-and-design-analysis.md)、[舊UC-01實作循序分析](../../_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/uc-01-implementation-sequence.md)。
- [現行schema](../../code/database/schema.sql)、[Service](../../code/backend/app/service.py)、[HTTP Adapter](../../code/frontend/src/repository.js)。
- [前次77項FR差異報告](requirements-code-comparison-2026-11-10.md)。

## 10. 獨立審查逐筆結果

兩個審查視角的重疊保留作交叉證據，項目總數不能當作互不重複的缺陷數。逐筆資料另存[審查JSON](diagram-review-findings-2026-11-10.json)。

### adversarial

1. 原PDF把Owner放在EVENT_ORGANIZER的1～5人團隊，與現行owner_id獨立設計不同。
   - 位置：PDF實體33頁圖3-5-1；_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1593；code/database/schema.sql:178、234。
   - 對齊方式：重畫Owner／created_by及共辦歷史關聯；在任共辦最多4位另註條件。
   - 影響：讀者可能誤以為Owner必須另有organizer紀錄。

2. 分類ER最小基數為1，與只名稱草稿可零分類矛盾。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1602、1916；code/backend/app/domain.py:198。
   - 對齊方式：基礎關聯改0..*，發布時1～3分類另列條件。
   - 影響：照圖強制實作將阻擋合法草稿。

3. 活動UC圖只連Owner建立發布，漏有效會員建立及有權共辦操作。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1064-1086、1226；code/backend/app/service.py:555。
   - 對齊方式：補有效會員建立與有權主辦發布關聯；不要求先成為某場Owner。
   - 影響：產生建立首場活動前必須已是Owner的循環資格。

4. Email外部actor只關聯忘記密碼，漏其他帳號寄信協作。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1029、1034-1040、1053。
   - 對齊方式：補註冊驗證／重寄／換Email的外部寄信關聯。
   - 影響：無法完整辨識外部系統依賴。

5. 內部身分／時窗／唯一性檢查被畫成actor直接發動的業務目標。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1039、1049、1135、1169、1178。
   - 對齊方式：移為各案例前置、系統步驟或約束；共用included case需有正確語意。
   - 影響：難以辨認每次受限操作均必須驗證。

6. 泳道單一路徑依序通過Auto／Manual、人工審核及遞補。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1492-1518；PDF實體31頁。
   - 對齊方式：保留責任泳道，拆模式與結果分支；APPROVED直達簽到資格，WAITLISTED才待遞補。
   - 影響：誤導所有報名者都須人工審核並接受遞補。

7. 狀態圖只畫OPEN下架及復開OPEN，漏其他合法時間階段。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1540-1541、1556、1443。
   - 對齊方式：展開治理入口及按原時間恢復的守衛，禁止結束後復開或提前截止重開。
   - 影響：復開可能被理解為重新開放一般報名。

8. 舊UC01實作圖固定PUBLIC，漏已實作私人碼與指定邀請首次發布通知。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/uc-01-implementation-sequence.md:9、67、150；_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/public-recruitment-diagrams/seq-07.mmd:23；code/backend/app/service.py:592。
   - 對齊方式：依現行save_event重畫三模式及交易回滾；舊Public圖標歷史日期。
   - 影響：將已完成分支錯寫成尚未實作。

9. 舊報名圖虛構現行後端要求PUBLIC，漏指定邀請及無容量分支。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/public-recruitment-diagrams/seq-10.mmd:17；code/backend/app/service.py:604、611。
   - 對齊方式：公開情境標前置條件，完整UC02則畫has_access及三模式規則。
   - 影響：完整報名授權與候補例外無法追溯。

10. 舊重設圖稱未撤銷Email變更鏈，但現行consume已使其失效。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/public-recruitment-diagrams/seq-04.mmd:30；_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/public-recruitment-use-cases-and-design-analysis.md:806；code/backend/app/service.py:178。
   - 對齊方式：若保留該圖，補同交易使EMAIL_CHANGE憑證過期並更新缺口敘述。
   - 影響：把已修正的一致性行為誤列未完成。

11. 舊通知圖僅snapshot及刷新，漏現行兩秒專用輪詢與已讀投影競態保護。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/public-recruitment-diagrams/seq-13.mmd:9-21；code/frontend/src/App.jsx:303-336。
   - 對齊方式：若沿用，補GET notifications、樂觀已讀及失敗恢復／順序保護。
   - 影響：圖文遺漏現行即時回饋與競態處理。

12. 需求報名循序未明示報名寫入與通知的共同交易。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:2227-2232；code/backend/app/service.py:601-623。
   - 對齊方式：畫BEGIN、活動鎖、報名及通知INSERT、COMMIT／ROLLBACK，成功在commit後。
   - 影響：可能被讀成先提交報名再另寫通知。

13. 需求邏輯圖未標明與現行MySQL鎖及技術資料表的層次差異。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1580、2173、2206；code/backend/app/db.py:5-50。
   - 對齊方式：保留邏輯ER，另附schema映射／技術表與實作交易責任。
   - 影響：把邏輯類別誤當既有程式類別或漏掉技術依賴。

### edge-case-hunter

1. 舊實作只畫Public，忽略受限模式。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/uc-01-implementation-sequence.md:9、61、105、150；code/backend/app/service.py:592-597。
   - 對齊方式：補三模式、房碼競爭與首次發布邀請通知。
   - 影響：漏掉必須一起提交的寫入。

2. UC01只描述先持久化完整草稿，漏直接發布及最低暫存。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1237-1249；code/backend/app/main.py:176-182；code/backend/app/service.py:581-589。
   - 對齊方式：補名稱草稿及直接發布；首次失敗只保留表單，既有草稿才留資料庫原值。
   - 影響：將暫存誤作發布必經步驟且錯述失敗保證。

3. 已先發布的舊提交需求要拒絕，現行API卻進受限編輯。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1253；code/backend/app/service.py:569-575。
   - 對齊方式：保留需求差異註記，明示需重讀；不得虛構已有版本衝突保護。
   - 影響：共同主辦先發布後仍可能被另一舊提交覆寫允許欄位。

4. UC02混寫報名截止與人工審核截止。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1271、1293；code/backend/app/service.py:605、637。
   - 對齊方式：申請驗OPEN；審核可延續至開始前30分鐘。
   - 影響：提前關閉合法人工審核。

5. Auto及核准／拒絕均被導向人工審核或遞補。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1496-1516。
   - 對齊方式：拆模式與結果節點，核准／候補／拒絕分開。
   - 影響：正式資格路徑失真。

6. 公開子案例直接代替UC02會漏受限存取及邀請制無容量。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/public-recruitment-diagrams/seq-10.mmd:16-25；seq-11.mmd:22-24；code/backend/app/service.py:611-617。
   - 對齊方式：保留子案例標籤或補三模式授權與容量例外。
   - 影響：指定名單被誤畫成額滿候補。

7. 需求圖的候補公平及截止結案容易被誤示已實作。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:1283、1293；code/backend/app/service.py:535-539、640、735-738。
   - 對齊方式：明標FIFO優先及FR076持久化結案為需求待補，現況只畫存在程序。
   - 影響：掩蓋候補插隊與關閉結果缺漏。

8. 需求圖先提交結果再建通知，未畫共同交易。
   - 位置：_bmad-output/planning-artifacts/srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md:2226-2228；code/backend/app/service.py:619-644。
   - 對齊方式：結果更新與通知INSERT同交易，成功後commit及回應。
   - 影響：設計可能分兩次提交而遺失結果通知。
