# 資料庫

MySQL 建表腳本，依軟體需求分析文件「參、四、實體關聯圖與資料字典」的 ER Model
（[system-er-model.mmd](../../_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/system-er-model.mmd)）建立。

- 29 張表、65 個外鍵。FR-073 的接任提名、回覆及交接依據記錄於 `ownership_nomination`，主辦權移轉結果仍記錄於 `ownership_transfer`。
- 另依資料字典、FORM-1.0 與 [system-er-model.md](../../_bmad-output/planning-artifacts/prds/prd-SE-final-project-2026-10-24/system-er-model.md) 的「實體與主要資料」表，補上 34 個 ER 圖沒畫出的欄位，既有資料表共 206 個欄位，見下方「ER 圖以外補充的欄位」
- 已在 MySQL 26.10.0 測試可完整建立

## 匯入

```bash
mysql -u root -p < code/database/schema.sql
```

也可以在 MySQL Workbench 開啟 `schema.sql`，按 Run 執行。

**注意**：腳本開頭會 `DROP DATABASE IF EXISTS event_registration`，重新匯入會清空資料庫裡所有資料。

匯入後會有一個 `event_registration` 資料庫，並預先放入 FORM-1.0 的 9 個活動分類（`CAT-001`～`CAT-009`）與 6 個檢舉原因（`RR-001`～`RR-006`）。

## 自動驗證

安裝 Python 3 並啟動 Docker 後，在專案根目錄執行：

```bash
python tests/database/test_constraints.py
```

測試會使用獨立的 MySQL 26.10.0 容器，不開放主機連接埠、不連接既有資料庫，
結束後刪除測試容器與資料。首次執行會下載 MySQL 映像。
驗證涵蓋建表、初始選項、必填文字的空值／空白與 Unicode 長度邊界，以及報名截止前 90 分鐘的限制。
修改資料庫或 schema 測試檔案的 PR 也會透過 GitHub Actions 執行此測試。完整本機測試與報告入口見 [tests/README.md](../../tests/README.md)。

## 設計說明

| 項目 | 做法 | 依據 |
| --- | --- | --- |
| 識別值 | `VARCHAR(36)`，後端產生 UUID 放入 | G04 不透明識別值 |
| 文字長度 | 依 FORM-1.0 的字數上限，例如暱稱 30、自介 100、Email 254 | F01、F05、F17、F22、F25、G02 |
| 時間 | `DATETIME`，以台灣時間儲存 | G06 |
| 房間碼 | `CHAR(6)`，只接受 6 位數字，保留前導 0 | G07 |
| 外鍵 | 不使用 `ON DELETE CASCADE` | 約束 16：重要歷史不得物理刪除 |
| 可空欄位 | ER 標示 nullable 的欄位，加上 FORM 規定的選填欄位（`user.bio`、`user.city`），以及活動草稿階段可不填的設定與時間欄位 | ER Model、F05、G09 |

### 列舉代碼

文件只列出中文選項的欄位，這裡定了英文代碼。若組員要改代碼，前後端要一起改。

| 欄位 | 代碼 |
| --- | --- |
| `user.gender` | `MALE` 男、`FEMALE` 女、`OTHER` 其它 |
| `user.platform_role` | `USER`、`ADMIN` |
| `user.account_status` | `ACTIVE`、`SUSPENDED` 停權 |
| `email_verification.purpose` | `REGISTRATION` 註冊驗證、`EMAIL_CHANGE` 更換 Email |
| `event.event_type` | `FORMAL` 正式活動、`SOCIAL` 社交揪團 |
| `event.visibility`、`time_poll.access_mode` | `PUBLIC`、`PRIVATE_ROOM`、`INVITATION_ONLY` |
| `event.approval_mode` | `AUTO`、`MANUAL` |
| `event.status` | `DRAFT`、`SCHEDULED`、`OPEN`、`CLOSED`、`CHECKIN_OPEN`、`ONGOING`、`ENDED`、`CANCELLED`、`TAKEN_DOWN` |
| `registration.status` | `PENDING`、`WAITLISTED`、`APPROVED`、`REJECTED`、`CANCELLED` |
| `waitlist_offer.offer_type` | `WAITLIST` 候補遞補、`MANUAL_JOIN` 人工加入 |
| `check_in.method` | `SELF` 自助、`MANUAL` 人工 |
| `report.status` | `PENDING` 未處理、`IN_PROGRESS` 處理中、`CLOSED` 已結案 |
| `report.result` | `SUBSTANTIATED` 成立、`UNSUBSTANTIATED` 不成立 |
| `event.region`、`user.city` | G05 的 23 個縣市名稱，直接存中文 |

以下欄位文件寫明「代碼由設計定義」，目前只用 `VARCHAR`，沒有限制允許值：
`invitation.status`、`poll_invitation.status`、`cancellation_request.status`、`waitlist_offer.status`、`review.delete_source`、`registration.closed_result`、`ownership_transfer.outcome`、`audit_log.outcome`。

### 資料庫擋得住的規則

`CHECK`、`UNIQUE` 與外鍵已實作以下規則，違反時 MySQL 會直接拒絕寫入：

- Email 唯一；憑證雜湊唯一
- 房間碼為 6 位數字，且只能屬於活動或調查其中一個
- 檢舉目標只能是活動或評論其中一個
- 活動結束晚於開始；報名結束不晚於活動開始前 90 分鐘；人數上限 1～9,999；活動不能以自己為「再辦一次」的來源
- 每筆報名至多一筆取消申請、一筆簽到
- 星等 1～5；調查時段每格 30 分鐘
- 同一調查日期不重複、同一日期的時段不重複、每人每調查一份回覆
- 同一事件對同一收件人只有一則通知
- 分類名稱、檢舉原因名稱不重複
- 活動名稱必填（草稿也要），不可為空字串或全空白；活動地區只能是 23 個縣市之一
- 檢舉說明必填，不可為空字串或全空白；檢舉改為已結案時必須有結案判定；檢舉原因至少適用活動或評論其中一種

### 要由後端檢查的規則

這些規則牽涉多筆資料或狀態，資料庫的結構限制做不到，後端寫入前必須檢查：

- 同一會員同一活動不得有重複的「有效」報名（歷史可多筆，所以沒有對 `(event_id, user_id)` 設唯一）
- 每場活動 1～3 個分類；每個調查 1～5 個日期
- 每場活動最多 4 位在任共同主辦；主辦團隊與參與者互斥
- 每人每場活動最多一篇有效評價（本人刪除後可重發）
- 已核准人數加保留名額不得超過容量
- 調查回覆選取的時段必須屬於同一調查

## ER 圖以外補充的欄位

`system-er-model.md` 說明 ER 圖只畫主鍵、外鍵與少量關鍵屬性，其他業務欄位列在「實體與主要資料」表。以下欄位來自該表、資料字典或 FORM-1.0，已加進 `schema.sql`，SQL 註解標示「資料字典補充」或「實體表補充」。**建議 ER 圖也同步補上**，報告裡的圖才會跟資料庫一致。

| 資料表 | 補充的欄位 | 規則 | 出處 |
| --- | --- | --- | --- |
| `event` | `title` | 1～100 字，草稿也必填 | 實體表、資料字典、F09、G09 |
| `event` | `description` | 1～5,000 字，發布時必填 | 實體表、資料字典、F09 |
| `event` | `region` | G05 縣市，發布時必填 | 資料字典、F09 |
| `event` | `location` | 1～200 字，發布時必填 | 實體表、資料字典、F09 |
| `event` | `cancel_reason`、`cancelled_at` | 取消原因與時間 | 實體表 |
| `event` | `taken_down_at` | 下架時間（原因已有 `takedown_reason`） | 實體表 |
| `event` | `deleted_at` | 刪除標記，軟刪除，有值表示已刪 | 實體表 |
| `time_poll` | `description` | 選填，0～2,000 字 | 實體表、資料字典、F17 |
| `invitation` | `issued_at`、`responded_at`、`revoked_at` | 發出、接受或拒絕、撤銷時間 | 實體表 |
| `registration` | `reviewed_at` | 審核時間 | 實體表 |
| `registration` | `reason` | 拒絕必填，1～500 字 | 實體表、資料字典、F14 |
| `registration` | `closed_result` | 關閉結果，代碼待定 | 實體表、資料字典 |
| `waitlist_offer` | `issued_at`、`resolved_at` | 發出與結案時間 | 實體表、資料字典 |
| `review` | `text` | 選填，0～300 字，沒填存空字串 | 實體表、資料字典、F21 |
| `review` | `created_at`、`updated_at` | 建立與最後修改時間 | 實體表 |
| `review` | `delete_reason` | Admin 刪除原因，1～1,000 字 | 實體表、F24 |
| `notification` | `title`、`body` | 通知標題與依收件人資格裁切後的內容 | 實體表 |
| `report` | `explanation` | 必填，1～1,000 字 | 實體表、資料字典、F23 |
| `report` | `result` | 成立／不成立，結案時必填 | 實體表、資料字典、F24 |
| `report` | `created_at`、`handled_at` | 提出與最近處理時間 | 實體表 |
| `report_reason` | `applies_to_event`、`applies_to_review` | 至少適用一種目標 | F25 |
| `ownership_transfer` | `outcome` | 移轉結果，代碼待定 | 資料字典 |
| `audit_log` | `outcome` | 動作結果，代碼待定 | 資料字典 |
| `audit_log` | `before_state`、`after_state` | `JSON` 格式，不可存敏感個資或憑證 | 實體表 |
| `audit_log` | `summary` | 經過濾的摘要 | 實體表 |

「發布時必填」的欄位在資料庫允許空值，因為草稿可以先不填，由後端在發布時檢查。
