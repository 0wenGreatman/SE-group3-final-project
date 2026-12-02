# JoinPal 物件設計文件章節壹與參內容評估

日期：2026-11-18（Asia/Taipei）

審查來源：mid-docs/D-物件設計文件-軟工期中-G3.docx，v1.1。
本次僅評估章節壹與參的內容，對照本機程式碼及部署設定；章節貳作為上下文。未修改原 Word 或程式碼，未重新執行功能測試，未驗證線上部署狀態，也未進行頁面排版評分。

## 整體判斷

章節壹保留系統定位、架構圖與分層職責即可，宜刪減提前出現的實作細節與重複敘述，並修正超出程式碼證據的保證。章節參的 ECB 與「問題—實作—取捨」框架值得保留，但需重新校準物件角色、模式名稱與限制。

章節分工宜為：壹說明系統全貌；貳說明各模組物件與互動；參解釋責任分配與設計選擇。15 個功能子系統、9 個程式碼 Mixin 與 3 個共用支援機制屬不同分類，不宜讓讀者誤認三者一對一映射。

「完整覆蓋78項FR、38項BR」不能只由本次靜態章節核對推出。若無逐條追溯與驗收依據，建議寫成「以SRS的78項功能需求與38項業務規則為設計依據」。此建議不表示已判定某項需求未實作。

## 技術準確性視角

| 位置 | 問題或觸發條件 | 建議改法 | 未修正的影響 | 程式碼證據 |
| --- | --- | --- | --- | --- |
| 壹二 API／參一 Boundary | Controller 絕不查資料庫與健康檢查實作不符 | 改為業務端點原則上委派 Service，健康檢查可直接探測資料庫 | 把原則當成完全遵守的實作事實 | code/backend/app/main.py:194–198 |
| 壹二 Presentation／參一 Boundary | 前端只呈現且嚴禁計算狀態名額與實作不符 | 允許顯示用推導與預檢；後端交易內重驗並決定權威結果 | 無法解釋前後端規則分工 | code/frontend/src/domain.js:94、180；code/frontend/src/pages/Hosting.jsx:371 |
| 參一 Entity | 將 Database、Table、資料表一併等同領域 Entity | 以 User、Event、Registration 等領域資料概念說明；註明 Core／RowMapping 實作，Database 為基礎設施 | 混淆領域、映射與連線管理責任 | code/backend/app/db.py:48–63；code/backend/app/service.py:60–62 |
| 參一 Control | 外部郵件傳輸與用例協調全部列為 Control | Service 為用例控制，worker 為工作協調，mail/gmail 為郵件基礎設施與外部介接 | ECB 分類失去責任區別 | code/backend/app/mail.py:21–34；code/backend/app/main.py:39–47 |
| 參二 Bridge | App 並未提供 HTTP／mock 集中切換點 | 描述為 HTTP API Facade 與獨立測試替身，移除已實作 Bridge 的主張 | 讀者誤認已有可替換抽象與實作結構 | code/frontend/src/App.jsx:20、209；code/frontend/tests/flow-a.test.js:3 |
| 參二 Bridge／Repository | 舊 mock 不具現行 HTTP adapter 的完整功能契約 | 註明 mock 支援早期部分流程，不能當完整替代品 | 維護者可能錯估替換後的功能相容性 | code/frontend/src/repository.js:111–118；code/frontend/src/mock-repository.js:145 |
| 壹一 稽核 | audit_log 未受資料庫不可變更機制保護 | 改為應用程式以追加方式保存且未提供修改刪除 API | 把應用層慣例誤當不可竄改保證 | code/database/schema.sql:554–570；code/backend/app/governance.py:39–44 |
| 壹二 共用支援 | cleanup_gates 不由 sweep 背景觸發 | 分開描述活動期限結算與房碼／寄信入口的有界清理 | 誤認無請求時仍會定期清理限流資料 | code/backend/app/registrations.py:383–392；code/backend/app/gaps.py:85；code/backend/app/service.py:285 |
| 壹二 背景工作 | 五秒與同時執行的敘述不精確 | 依序完成寄信與 sweep 後等待五秒；處理時間另計 | 錯估結算延遲與吞吐量 | code/backend/app/main.py:39–47 |
| 參二 Outbox | 零 I/O 阻塞且未說明寄送限制 | 改為不等待外部寄信，仍須資料庫提交；補可能重複與嘗試上限 | 把寄信解耦當成無 I/O 或保證送達 | code/backend/app/service.py:93–95；code/backend/app/mail.py:17–39 |
| 參二 鎖定 | 有限重試不能徹底避免死鎖失敗 | 改為降低風險，耗盡重試仍可能回傳暫時性錯誤 | 無法解釋現行 409／503 失敗路徑 | code/backend/app/governance.py:15–24；code/backend/app/engagement.py:57–64 |
| 壹二 Persistence | 無 ON DELETE CASCADE 不能推出完整保留所有歷史 | 限定為關鍵業務歷史依流程保留；技術與暫存資料依用途刪除 | 誤認可還原每次收藏與調查選擇 | code/backend/app/engagement.py:31–43；code/backend/app/polls.py:247–255 |
| 參二 六項設計樣式 | 設計樣式、架構模式與實作策略混列 | 分清 Facade、Service Layer／Mixin、Outbox、併發策略及 Derived State 的定位 | 課程評閱者可能質疑樣式命名與實作不相符 | code/backend/app/service.py:52；code/backend/app/domain.py:249–262 |

## 邊界情況視角

以下保留獨立審查視角的發現，與上表重疊處代表同一主張同時存在準確性與保證邊界問題，並非額外獨立缺陷。

| 位置 | 問題或觸發條件 | 建議改法 | 未修正的影響 | 程式碼證據 |
| --- | --- | --- | --- | --- |
| 壹二 背景工作／參二 Outbox | 寄信緩慢或資料庫失敗時不能維持固定五秒結算 | 寫明依序處理後等待五秒，寄信資料庫異常可略過該輪 sweep | 將等待間隔誤當結算延遲上限 | code/backend/app/main.py:39–47；code/backend/app/mail.py:15–39 |
| 壹二 期限與待辦結算 | 沒有新限流請求時不會觸發 cleanup_gates | 改為寄信及房碼入口觸發有界清理 | 把請求觸發工作誤作背景排程 | code/backend/app/gaps.py:85；code/backend/app/service.py:285 |
| 壹一／參二 鎖定 | 死鎖或收件人競爭超過有限重試次數 | 說明有限重試與耗盡後 409／503 | 對請求永不失敗產生錯誤預期 | code/backend/app/governance.py:15–24；code/backend/app/engagement.py:57–64；code/backend/app/main.py:77–80 |
| 壹一 稽核 | 持資料庫寫入權限者可修改刪除稽核表 | 限定為應用程式追加保存，沒有資料庫強制不可變更保證 | 將追加慣例誤認為防竄改機制 | code/database/schema.sql:554–570；deploy/gcp/README.md:63–66 |
| 參二 Outbox | 郵件已被供應商接受但狀態未成功提交 | 補充同交易保證止於待寄紀錄；寄送可能重複且不保證最終成功 | 忽略外部寄送與資料庫提交的失敗窗口 | code/backend/app/mail.py:25–39 |
| 壹二／參二 Outbox | 嘗試達二十次後郵件停止自動領取 | 改為最多嘗試二十次含首次，達上限仍保留紀錄 | 重試次數與耗盡後行為不明 | code/backend/app/mail.py:17、36、39 |
| 參二 冪等掃描 | 掃描時間跨過自動遞補截止或活動結束 | 改為同一到期事項不重複套用；時間與其他交易仍影響後續結果 | 把冪等誤當不同時間與順序結果必然等價 | code/backend/app/registrations.py:192–210、318–347、363–366 |
| 參二 Outbox | 主請求仍等待資料庫讀寫與提交 | 改為主請求不等待外部寄信 I/O | 把移出寄信誤當完全無 I/O 等待 | code/backend/app/service.py:93–95；code/backend/app/mail.py:11–39 |

## 章節結構視角

本文件協助軟工課程老師與同學理解需求如何落實為物件責任與合作關係，適用「概念解說」結構，由全貌逐步進入具體實作。

| Pass | 原內容 | 建議處理 | 理由與估計字數影響 |
| --- | --- | --- | --- |
| structure | 壹之一五大技術特色長段 | CONDENSE／MOVE：保留概覽，鎖定、函式與重試細節移參章 | 避免在系統全貌建立前過早進入細節；估減97計量單位 |
| structure | 壹之二分層段落與六列表格 | MERGE／CONDENSE：保留圖與表，段落只說協作及依賴方向 | 減少同一資訊雙重呈現；估減228單位 |
| structure | 壹之二（五）混放層級、部署與橫切政策 | MOVE：依責任層、部署環境、跨層政策分別說明 | 重新安置，淨影響約0 |
| structure | 反覆出現15／9／3 | QUESTION：首次出現即說明功能劃分與程式碼切分不同 | 補足理解支架；估增50單位 |
| structure | 參之一 ECB 大量列檔名 | CONDENSE／補例：各角色保留代表項，補一個會員報名合作例 | 從檔案分類轉向責任合作；淨增約15單位 |
| structure | 參之二六項並列大表 | MOVE：按介面與服務組織、交易背景、狀態併發分組 | 減少不同抽象層級混比；估增20單位 |
| structure | 「效益與取捨」欄主要只有效益 | QUESTION：各項統一寫採用原因、收益、限制 | 使參章補足貳章沒有解釋的設計理由；估增60單位 |
| structure | 未來 EventState 九子類與現況混列 | MOVE：未來候選方案移表後，與既有實作分開 | 不應將子類數量或符合OCP視為既定重構結論；搬移淨影響約0 |

結構計量腳本對擷取範圍計得2742單位，計量法包含中日韓字元與空白分隔的其他詞，也含擷取索引及表格分隔符，不能當作Word中文字數。上列縮減量均為估計，合計約減180單位（6.6%）；目的為刪重複並補合作說明。架構圖與分層概覽應保留，不宜只為縮短而刪除。

## 建議調整後的內容安排

- 壹之一：平台定位、服務對象、三種活動形式、需求依據與本文件範圍。
- 壹之二：沿用架構圖，配一份分層職責表；補請求流向，簡述部署與橫切機制。
- 參之一：ECB的角色與代表物件，區分領域概念及Core持久化實作，補一個會員報名合作例。
- 參之二：實際採用的Facade、Service Layer與Mixin組織方式。
- 參之三：Outbox、狀態推導、悲觀鎖與冪等結算等架構決策及其限制。

範例合作敘述可寫：「會員由報名介面提交請求，前端API封裝送至FastAPI路由；路由呼叫Service.apply()，服務在交易內檢查會員、活動存取權、活動狀態與名額，並操作活動及報名資料。前端可預先推導顯示狀態，但最終可否報名及名額分配由後端交易決定。」

取捨可具體寫成：Facade集中通訊契約，但介面擴充需要同步維護呼叫端；Mixin便於共用交易與工具，但增加隱含方法依賴及多重繼承維護成本；Outbox將寄信移出主請求，但需處理積壓、耗盡與重複寄送；狀態推導避免依賴排程更新狀態欄，但規則集中度與可測試性須持續維護；活動列鎖保護同場名額一致性，但熱門活動操作需等待且仍可能遇到有限重試後失敗。

對應機器可讀紀錄：D-object-design-review-2026-11-18.json。

