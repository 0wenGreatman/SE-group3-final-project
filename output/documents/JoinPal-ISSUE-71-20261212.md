# JoinPal Issue #71 期末驗收紀錄

依測試計畫 v1.4，應用程式基線為 `b023d4af66afa147587c2d4071ce590cd1ffbf17`。部署使用該 commit 對應的 Artifact Registry digest。執行程式與報告保存在本機 `codex/issue-71-acceptance` 分支，原輪次的去敏證據依 `run_id` 保存在此工作樹的 `output/test-runs/`。 [Issue #71](https://github.com/0wenGreatman/SE-group3-final-project/issues/71) · [測試計畫](JoinPal-TEST-PLAN.md) · [trace 去敏檢查](../test-runs/local-20261212-134433-bb60da/trace-credential-scan.json)

## 本機驗收

| 項目 | 狀態 | 結果與證據 |
| --- | --- | --- |
| AT-04 基線 | `PASS` | React／FastAPI／MySQL 真實堆疊 3/3 子案例。 [報告](JoinPal-AT-04-local-20261212-134307-d5d21a.md) |
| SYS-02 Windows Chrome | `PASS` | Windows 11、Chrome 158.0.8127.108。AT-01～04 各三輪，12/12 流程、21/21 Playwright 子案例。 [報告與 trace 索引](JoinPal-SYS-02-DESKTOP-local-20261212-134433-bb60da.md) |
| SYS-02 Windows Edge | `PASS`（人工） | 使用者回報親自測試，12/12 輪通過。先前本機 Playwright 因 Edge 安裝權限阻塞的紀錄仍保留。 [原自動化紀錄](JoinPal-SYS-02-DESKTOP-local-20261212-134433-bb60da.md) |
| SYS-02 Android／iPhone | `PASS`（實機人工） | 使用者回報親自以 Android、iPhone 實機測試，Android 3/3、iPhone 3/3 通過。 |
| SYS-03 | `PASS` | MySQL 暫停期間讀寫均返回可辨識 HTTP 503，恢復後確認原交易保留，失敗寫入無殘留。Mailpit 單獨中斷後交易保留，Outbox 達上限的郵件不再投遞、一般郵件恢復後投遞一次。背景逾期、通知及稽核對帳成功。既有交易回滾、回應遺失及 Gmail／Outbox 套件 31 項通過。 [重跑](JoinPal-SYS-03-local-20261212-135312-c915a3.md) |
| ST-02 | `PASS` | 同會員 20 筆皆在首筆回應前送出，1 筆核准、19 筆重複拒絕，舊歷史保留。最後一席其中 1 筆核准、另 1 筆候補，通知無重複。 [首輪](JoinPal-ST-02-local-20261212-134619-4405fe.md) · [補強後](JoinPal-ST-02-local-20261212-135026-9f7222.md) |
| ST-03 | `PASS` | 10 筆併送產生 1 筆自助簽到及 9 筆 ALREADY，原時間相同。人工／自助競跑仍只有 1 筆，重複人工回 409，未核准與逾期不寫入。 [首輪](JoinPal-ST-03-local-20261212-134648-8bf264.md) · [補強後](JoinPal-ST-03-local-20261212-135100-cc415a.md) |
| PF-02 低負載 | `PASS` | 初跑人工核准 1,362 ms，遞補發邀 2,364 ms。2/2 通知由正常輪詢出現在各自收件者 DOM，MySQL 對帳成功。起點採提交請求時間的保守上界。 [預跑](JoinPal-PF-02-PILOT-local-20261212-135219-57bc03.md) · [補強選擇器後重跑](JoinPal-PF-02-PILOT-local-20261212-141222-4f3e17.md) |
| PF-01／02 本機聯跑 | `BLOCKED` | 60 個瀏覽器工作階段備妥，58／60 則在 5 秒內顯示，59／60 則有 MySQL 紀錄。負載器在維持期沒有驗得正式查詢送出，畫面結果僅為本機對照。 [量測報告](JoinPal-PF-01-02-local-20261212-223402-d03171.md) · [本機堆疊執行紀錄](JoinPal-PF-01-02-local-20261212-223340-0c9610.md) |

SYS-02 人工結果於 2026-12-12 依使用者回報補登。人工各輪的裝置與瀏覽器版本、逐輪截圖或 trace、手機簽到的資料庫對帳未隨回報提供。

SYS-03 首輪的測試帳號使用 Email 驗證器拒絕的 `.test` 網域，註冊回 422。另有 10 筆既有整合測試因 fixture 種子要求 `DEV_TOOLS=true` 而未進入測試本身。重跑改用 `example.com`，僅讓既有 pytest fixture 啟用示範資料，真 HTTP 故障演練仍保持 `DEV_TOOLS=false`。 [保留首輪報告](JoinPal-SYS-03-local-20261212-134830-10e176.md)

## 雲端隔離與驗收

- 首次盤點時，gcloud 選用的舊專案 `silicon-monitor-468004-k6` 無法列出 Cloud Run／Cloud SQL。由使用者確認 `project-663e79c1-6672-4984-baf` 後，使用登入中的 JoinPal 身分於 `asia-east1` 建立期末資源。
- 隔離測試入口為 `joinpal-final-qa`。首輪使用 `joinpal-final-qa-00001-bvq`，目前 100% 流量在 `joinpal-final-qa-00002-nvv`。Cloud SQL 專用來源 `joinpal-final-qa-db`，資料庫 `joinpal_qa`，IAM runtime 只能連線到這個 instance。未帶 IAM 憑證的 HTTPS 健康請求獨立驗證為 403。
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
| SYS-04 每日自動備份與展示時間 | `PASS`（備份）；展示待訂 | 已驗證每日 04:00（台北時間）排程與 14 份保留設定；2026-12-13 04:00 首份排程備份 `1797105600000` 狀態為 `SUCCESSFUL`。 |
| PF-01／02 隔離雲端優化複測（`pfopt7`） | `PASS` | 經四波後端與傳輸調優（連線池分離、`public_catalog_fingerprint`、`snapshot_engine` + `EXISTS` 旗標查詢、`GZipMiddleware`）並暫時升規 `joinpal-final-qa-db` 至 `db-custom-2-4096`，4 台預熱雲端服務跑完 `60,000/60,000` 查詢（`list/search/detail` `P95=0.115–0.118s`）、`50/50` 發布（`P95=0.394s`）及 `60/60` 瀏覽器通知於 5 秒內顯示（`189–2,353ms`），零錯誤零逾時。壓測後資料庫已降回 `db-f1-micro`。 [優化總結報告](JoinPal-PF-ST-OPTIMIZED-20261213.md) · [pfopt7 報告](JoinPal-PF-01-02-local-20261213-102204-a6b75f.md) |
| ST-01 雲端複測 | `PASS` | 驗收站修訂版 `joinpal-final-qa-00002-nvv` 將每容器併發上限調至 512，測試器先建立 40 條 HTTP/2 連線，每條分配 25 筆。1,000 筆皆在首筆回應前送出，全部回 HTTP 201。MySQL 確認 100 筆核准、900 筆候補、順位 1～900 及 2,000 則正確歸屬的通知。P95 26.406 秒。測試結束後已恢復最低執行個體設定。 [通過輪次](JoinPal-ST-01-CLOUD-local-20261212-161212-798f7e.md) · [千人首輪](JoinPal-ST-01-CLOUD-local-20261212-142018-c03160.md) · [舊修訂預熱重跑](JoinPal-ST-01-CLOUD-local-20261212-142425-8dfbdd.md) |
| ST-04 雲端複測 | `PASS` | 修訂版 `joinpal-final-qa-00002-nvv` 以資料庫即時時鐘排到期前、到期當秒和到期後請求。12/12 子案例通過，含取消、候補、容量改版競合與背景作業。 [雲端報告](JoinPal-ST-04-CLOUD-local-20261212-162857-b6ccd6.md) |
| ST-05／06 雲端預跑 | `PASS` | 10 位會員，維持 30 秒，共 180 筆業務請求，全數成功，資料對帳通過。停載後 4.98 秒內完成兩次成功探測。正式輪另判。 [10 人預跑](JoinPal-ST-05-06-CLOUD-local-20261212-163101-9e4b76.md) |
| ST-05／06 人員 B 腳本接線 | `PASS` | 接上已合併的 Locust 腳本與獨立 Cloud SQL，10 人預跑 79 筆，0 筆失敗，兩次恢復探測於停止後 6.016 秒內成功。較早使用短間隔的 100 人診斷輪保留，不列入正式階梯。 [預跑](JoinPal-ST-05-06-CLOUD-local-20261212-220951-193379.md) · [短間隔診斷](JoinPal-ST-05-CLOUD-invalid-local-20261212-220335-b316a5.md) |
| ST-05 隔離雲端優化階梯（`2651684`） | **最高穩定階 `200` 人** | 於 `db-custom-2-4096` + 4 台預熱 Cloud Run 完成階梯驗證：`100` 人 `3/3`（`0%` 失敗、`P95 0.125–0.141s`）、`200` 人 `3/3`（`0%` 失敗、`P95 0.203–0.234s`、`51.22–51.41 RPS`），`300` 人第 1／3 輪通過（`sql_cpu 88.2–91.5%`）、第 2 輪於 `58.875s` 觸發 `>=5%` 停測，故確定最高穩定階為 **200 人**、首次不穩定階為 **300 人**。 [優化總結報告](JoinPal-PF-ST-OPTIMIZED-20261213.md) |
| ST-06 隔離雲端優化結案 | `PASS` | 300 人首次超標輪（`st300r2c`）卸載後 `3.547s` 首次成功、`30.985s` 持續成功且 7/7 SQL 對帳全過；壓測後乾淨資料 `pfclose1` 重測 PF-01（`60,000/60,000`、`P95=0.105–0.109s`、`50/50` 發布）與 PF-02（`60/60` 5 秒內）雙雙滿分通過。 [優化總結報告](JoinPal-PF-ST-OPTIMIZED-20261213.md) · [pfclose1 報告](JoinPal-PF-01-02-local-20261213-122522-7eca87.md) |
| SYS-01 隔離版 | `NOT_RUN` | #71 將隔離版列為有額外簽核需求時執行。 [既有公開站紀錄](JoinPal-SYS-01-cloud-20261208.md) |

## 補強與既有對照

2026-12-12 再執行完整本機套件，前端單元 73 項、後端單元 56 項、MySQL／Mailpit 整合 341 項、資料庫結構 5 項均通過。ST-04 本機 12/12 通過。48／24 小時邊界、保留名額及跨日調查格點已在上述現有測試取證。 [整合回歸](JoinPal-LOCAL-INTEGRATION-local-20261212-161240-46c939.md) · [ST-04 本機複測](JoinPal-ST-04-local-20261212-161208-63a3c8.md)

| 案例 | 已執行／已查到證據 | 剩餘差距 |
| --- | --- | --- |
| UT-05～08 | 共享邊界資料讓 JS／Python 檢查生日、Unicode、房碼、草稿及發布、跨午夜狀態、簽到起點和評價。新增 adapter 的路徑／Cookie 模式／標頭、10 秒逾時、403／409／422、非 JSON、離線及中止斷言，另沿用跨身分通知防競合案例。前端 41 項、後端 31 項通過。 [報告](JoinPal-UT-05-08-local-20261212-140703-9d45d0.md) | 48／24 小時、保留扣位與跨日調查格點已由既有業務整合案例取證。 |
| IT-02／03 | AT-02 真實瀏覽器覆蓋私人房間、換碼、指定帳號、撤銷及最小本人歷史。本機整合已驗公開快照個資裁切、房碼鎖定前後的 HTTP 回應、期滿恢復及共用的 MySQL 郵件限流。 [矩陣](JoinPal-SYS-02-DESKTOP-local-20261212-134433-bb60da.md) · [API](../../tests/backend/test_api.py) · [限流](../../tests/backend/test_week_two_gaps.py) | 六種角色與同一端點的完整欄位表、限流回復的跨畫面對照。 |
| IT-04 | AT-01 真實畫面的草稿、發布及權限。既有共辦、移轉、編輯與再辦的後端案例。 [矩陣](JoinPal-SYS-02-DESKTOP-local-20261212-134433-bb60da.md) · [共辦權限](../../tests/backend/test_cohost_week_three_permissions.py) · [主辦與再辦](../../tests/backend/test_hosting.py) | 用接任後新工作階段補齊三種存取及通知受眾。 |
| IT-07 | AT-03 用獨立瀏覽器工作階段驗證兩位會員只能讀本人格點，建立者與 Admin 取得相同彙總及回覆名單。關閉後 Admin 無法轉換，建立者產生兩份不同草稿。獨立 HTTP 工作階段的後端測試亦通過。 [Chrome 矩陣](JoinPal-SYS-02-DESKTOP-local-20261212-134433-bb60da.md) · [整合回歸](JoinPal-LOCAL-INTEGRATION-local-20261212-161240-46c939.md) · [調查 API](../../tests/backend/test_profile_polls.py) | 已取得跨身分畫面及 API 欄位證據。 |
| IT-09 | AT-04、AT-07 和 AT-08 的評價資格、遮罩、收藏、公告收件及通知已讀分項通過。 [AT-07](JoinPal-AT-07-local-20261212-135844-617b4a.md) · [AT-08](JoinPal-AT-08-local-20261212-140018-153889.md) | 同場三角色畫面欄位及下架／公告交易競合由 Person B 補強。 |
| IT-10 | AT-08 真實堆疊 5/5，另有 AT-09 既有停復權及主辦交接。新增同一案件的 MySQL 整合，核對結案、原因停用、下架後才可對 Owner 停權、解停，及五次稽核、四份正確通知、原報名與下架狀態保留。 [AT-08](JoinPal-AT-08-local-20261212-140018-153889.md) · [AT-09](JoinPal-AT-09-local-20261207-231147-17cebe.md) · [同案複測](JoinPal-LOCAL-INTEGRATION-local-20261212-222051-48aee2.md) | 同場串接已取得 HTTP 與 MySQL 證據。 [環境阻塞](JoinPal-LOCAL-INTEGRATION-local-20261212-221829-e19ddb.md) · [首輪原始狀態斷言](JoinPal-LOCAL-INTEGRATION-local-20261212-221943-4a61db.md) |
