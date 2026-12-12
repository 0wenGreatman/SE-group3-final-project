# JoinPal Issue #71 期末驗收紀錄

依測試計畫 v1.4，應用程式基線為 `b023d4af66afa147587c2d4071ce590cd1ffbf17`。部署使用該 commit 對應的 Artifact Registry digest。執行程式與報告保存在本機 `codex/issue-71-acceptance` 分支，原輪次的去敏證據依 `run_id` 保存在此工作樹的 `output/test-runs/`。 [Issue #71](https://github.com/0wenGreatman/SE-group3-final-project/issues/71) · [測試計畫](JoinPal-TEST-PLAN.md) · [trace 去敏檢查](../test-runs/local-20261212-134433-bb60da/trace-credential-scan.json)

## 本機驗收

| 項目 | 狀態 | 結果與證據 |
| --- | --- | --- |
| AT-04 基線 | `PASS` | React／FastAPI／MySQL 真實堆疊 3/3 子案例。 [報告](JoinPal-AT-04-local-20261212-134307-d5d21a.md) |
| SYS-02 Windows Chrome | `PASS` | Windows 11、Chrome 158.0.8127.108。AT-01～04 各三輪，12/12 流程、21/21 Playwright 子案例。 [報告與 trace 索引](JoinPal-SYS-02-DESKTOP-local-20261212-134433-bb60da.md) |
| SYS-02 Windows Edge | `BLOCKED` | 原輪次 12 輪均因 Edge 未安裝阻塞。Playwright 已下載 Microsoft Edge，Windows 安裝記錄顯示 1925，須由有系統管理員權限的操作人員完成安裝。 |
| SYS-02 Android／iPhone | `NOT_RUN` | 需各用實體相機 3 次、獨立簽到資料、可從手機瀏覽器存取的測試入口、去敏畫面及 DB 對帳。 |
| SYS-03 | `PASS` | MySQL 暫停期間讀寫均返回可辨識 HTTP 503，恢復後確認原交易保留，失敗寫入無殘留。Mailpit 單獨中斷後交易保留，Outbox 達上限的郵件不再投遞、一般郵件恢復後投遞一次。背景逾期、通知及稽核對帳成功。既有交易回滾、回應遺失及 Gmail／Outbox 套件 31 項通過。 [重跑](JoinPal-SYS-03-local-20261212-135312-c915a3.md) |
| ST-02 | `PASS` | 同會員 20 筆皆在首筆回應前送出，1 筆核准、19 筆重複拒絕，舊歷史保留。最後一席其中 1 筆核准、另 1 筆候補，通知無重複。 [首輪](JoinPal-ST-02-local-20261212-134619-4405fe.md) · [補強後](JoinPal-ST-02-local-20261212-135026-9f7222.md) |
| ST-03 | `PASS` | 10 筆併送產生 1 筆自助簽到及 9 筆 ALREADY，原時間相同。人工／自助競跑仍只有 1 筆，重複人工回 409，未核准與逾期不寫入。 [首輪](JoinPal-ST-03-local-20261212-134648-8bf264.md) · [補強後](JoinPal-ST-03-local-20261212-135100-cc415a.md) |
| PF-02 低負載 | `PASS` | 初跑人工核准 1,362 ms，遞補發邀 2,364 ms。2/2 通知由正常輪詢出現在各自收件者 DOM，MySQL 對帳成功。起點採提交請求時間的保守上界。 [預跑](JoinPal-PF-02-PILOT-local-20261212-135219-57bc03.md) · [補強選擇器後重跑](JoinPal-PF-02-PILOT-local-20261212-141222-4f3e17.md) |

SYS-03 首輪的測試帳號使用 Email 驗證器拒絕的 `.test` 網域，註冊回 422。另有 10 筆既有整合測試因 fixture 種子要求 `DEV_TOOLS=true` 而未進入測試本身。重跑改用 `example.com`，僅讓既有 pytest fixture 啟用示範資料，真 HTTP 故障演練仍保持 `DEV_TOOLS=false`。 [保留首輪報告](JoinPal-SYS-03-local-20261212-134830-10e176.md)

## 雲端隔離與驗收

- 首次盤點時，gcloud 選用的舊專案 `silicon-monitor-468004-k6` 無法列出 Cloud Run／Cloud SQL。由使用者確認 `project-663e79c1-6672-4984-baf` 後，使用登入中的 JoinPal 身分於 `asia-east1` 建立期末資源。
- 正式測試入口為 `joinpal-final-qa`，固定修訂版 `joinpal-final-qa-00001-bvq`。Cloud SQL 專用來源 `joinpal-final-qa-db`，資料庫 `joinpal_qa`，IAM runtime 只能連線到這個 instance。未帶 IAM 憑證的 HTTPS 健康請求獨立驗證為 403。
- 使用 MySQL 8.0 Enterprise、單區 `db-f1-micro`、10 GiB SSD。來源每日 04:00（台北時間）排備份，保留 14 份，Cloud SQL 執行個體保護已開啟。Cloud Run 使用 Mailpit sidecar 接收測試 SMTP。
- 佈建操作來源 `e4724102-03ab-452d-aa5b-21ac00000025`，還原目的地 `7ba42e8a-6b16-47e6-9adb-e7ae00000025`。原始 SQL 操作可用 GCP CLI 查閱。 [佈建與驗收程式](../../deploy/gcp/setup-acceptance.ps1)

| 項目 | 狀態 | 結果與證據 |
| --- | --- | --- |
| SMK-01～03 | `PASS` | 同一修訂版 3/3，含 MySQL、首頁模組及訪客快照。 [報告](JoinPal-SMK-cloud-smoke-20261212-140842-3cb44e.md) |
| ST-02 雲端複測 | `PASS` | 2/2，與本機相同業務結果及 SQL 對帳。 [報告](JoinPal-ST-02-CLOUD-local-20261212-140915-7213e8.md) |
| ST-03 雲端複測 | `PASS` | 4/4，同樣保留唯一簽到及原簽到時間，重複人工回 409。 [報告](JoinPal-ST-03-CLOUD-local-20261212-140941-ed5619.md) |
| PF-02 隔離雲端低負載 | `PASS` | 首輪人工核准 5,972 ms，另一位收件者未完成初始化。延長初始化等待並先確認操作者連線後，人工核准 1,855 ms、遞補發邀 1,340 ms，2/2 通知與 DB 匹配。正式門檻維持 5 秒。 [首輪](JoinPal-PF-02-PILOT-CLOUD-local-20261212-141506-ffd3ad.md) · [重跑](JoinPal-PF-02-PILOT-CLOUD-local-20261212-141653-c49b1d.md) |
| SYS-04 還原演練 | `PASS` | 隨選備份 `1797055842304` 還原至 `joinpal-final-qa-restore-db`。備份前的兩位會員與一筆活動完整復原，備份後新增的一筆活動未出現在還原資料。還原站兩角色可登入，會員可查詢及送出報名，Cloud SQL 確認唯一核准。RPO 上界 1 分 48 秒，RTO 14 分 5 秒，均合格。 [報告](JoinPal-SYS-04-RESTORE-local-20261212-141016-31e39c.md) |
| SYS-04 追加隨選備份 | `PASS` | 驗收來源庫 `joinpal-final-qa-db` 的備份 `1797060031844` 於 2026-12-12 15:20:31 開始，15:21:52 完成（台北時間）。Cloud SQL 回報 `SUCCESSFUL`。 |
| SYS-04 每日自動備份與展示時間 | `PENDING` | 已驗證每日排程與 14 份保留設定，首份自動備份待核對。展示時間仍待確認。 |
| PF-01／02 同輪 | `NOT_RUN` | 需共用 60 秒升載／300 秒維持區間、測試資料和 Person B 的 PF-01 發送器。低負載預跑的 2 筆不計入正式 60 筆。 |
| ST-01 雲端複測 | `FAIL` | 預跑原有 14/20 筆在首筆回應前送出，加入同場資料列同步門檻後 20/20 通過。千人首輪 563 筆 HTTP 201（核准 100／候補 463）、437 筆 HTTP 500，入口日誌顯示 437 筆均未分配到容器。同修訂版預熱兩個執行個體後，564 筆 HTTP 201（核准 100／候補 464）、436 筆 HTTP 429。兩輪均未達千人完整回覆及送出重疊要求。已恢復原最低執行個體設定。 [預跑首輪](JoinPal-ST-01-CLOUD-local-20261212-141843-91372e.md) · [預跑重跑](JoinPal-ST-01-CLOUD-local-20261212-141951-ec29bb.md) · [千人首輪](JoinPal-ST-01-CLOUD-local-20261212-142018-c03160.md) · [預熱重跑](JoinPal-ST-01-CLOUD-local-20261212-142425-8dfbdd.md) |
| ST-04～06 雲端複測 | `NOT_RUN` | 需排開同輪正式效能與還原時段，沿用 Person B 的時間邊界與 Locust 驅動程式。 [人員 B 本機紀錄](https://github.com/0wenGreatman/SE-group3-final-project/issues/72) |
| SYS-01 隔離版 | `NOT_RUN` | #71 將隔離版列為有額外簽核需求時執行。 [既有公開站紀錄](JoinPal-SYS-01-cloud-20261208.md) |

## 補強與既有對照

| 案例 | 已執行／已查到證據 | 剩餘差距 |
| --- | --- | --- |
| UT-05～08 | 共享邊界資料讓 JS／Python 檢查生日、Unicode、房碼、草稿及發布、跨午夜狀態、簽到起點和評價。新增 adapter 的路徑／Cookie 模式／標頭、10 秒逾時、403／409／422、非 JSON、離線及中止斷言，另沿用跨身分通知防競合案例。前端 41 項、後端 31 項通過。 [報告](JoinPal-UT-05-08-local-20261212-140703-9d45d0.md) | 48／24 小時、保留扣位與跨日調查格點仍按各既有業務測試個別查驗。 |
| IT-02／03 | AT-02 真實瀏覽器覆蓋私人房間、換碼、指定帳號、撤銷及最小本人歷史。已有公開快照個資裁切和房碼／郵件限流 API 斷言。 [矩陣](JoinPal-SYS-02-DESKTOP-local-20261212-134433-bb60da.md) · [API](../../tests/backend/test_api.py) · [限流](../../tests/backend/test_week_two_gaps.py) | 六種角色與同一端點的完整 HTTP 欄位表、限流回復的跨畫面對照。 |
| IT-04 | AT-01 真實畫面的草稿、發布及權限。既有共辦、移轉、編輯與再辦的後端案例。 [矩陣](JoinPal-SYS-02-DESKTOP-local-20261212-134433-bb60da.md) · [共辦權限](../../tests/backend/test_cohost_week_three_permissions.py) · [主辦與再辦](../../tests/backend/test_hosting.py) | 用接任後新工作階段補齊三種存取及通知受眾。 |
| IT-07 | AT-03 真實畫面覆蓋個人回覆隔離、截止與轉成兩份草稿。已查到跨用戶及建立者彙總後端案例。 [矩陣](JoinPal-SYS-02-DESKTOP-local-20261212-134433-bb60da.md) · [調查 API](../../tests/backend/test_profile_polls.py) | 用 Admin 工作階段讀同一份調查並補欄位對帳。 |
| IT-09 | AT-04、AT-07 和 AT-08 的評價資格、遮罩、收藏、公告收件及通知已讀分項通過。 [AT-07](JoinPal-AT-07-local-20261212-135844-617b4a.md) · [AT-08](JoinPal-AT-08-local-20261212-140018-153889.md) | 同場三角色畫面欄位及下架／公告交易競合由 Person B 補強。 |
| IT-10 | AT-08 真實堆疊 5/5，含檢舉、管理處置、下架後本人歷史與稽核。另有模擬 API 的角色／畫面回歸 83 項通過。 [AT-08](JoinPal-AT-08-local-20261212-140018-153889.md) · [模擬 API 回歸](JoinPal-PLAYWRIGHT-REGRESSION-local-20261212-135844-9013a8.md) | 從結案串到停復權，對同一案例逐項核對跨操作稽核及通知。 |
