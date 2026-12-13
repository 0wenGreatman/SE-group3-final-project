# JoinPal Issue #71 / #83 雲端效能調優與 PF-01／02、ST-05／06 複測總結報告

- 對應議題：[Issue #71](https://github.com/0wenGreatman/SE-group3-final-project/issues/71) · [Issue #83](https://github.com/0wenGreatman/SE-group3-final-project/issues/83)
- 測試計畫：[JoinPal-TEST-PLAN.md](JoinPal-TEST-PLAN.md)
- 優化分支：`perf/issue-71-cloud-tuning`（自基線 `56902c8dcd7d11ccc601ed1292a25b5eff1ab84a` 延伸）
- 最新程式碼 commit：`2651684eeafd21bc53767f8811e71acae8a5af11`
- 隔離測試專案與區域：`project-663e79c1-6672-4984-baf`、`asia-east1`
- 公開站影響：未更動 `joinpal-public` 與 `joinpal-mysql`

## 1. 四波最佳化變更總覽

| 波次 | Commit | 修改項目與目的 |
| --- | --- | --- |
| Wave 1 | `a83db3891b2a169e3766dbb41557636540b2cfed` | 新增可調 `DB_POOL_*`、`track_timing()` 與 `Server-Timing` 量測；在 `db.py:migrate()` 補四組熱路徑複合索引；`/api/notifications` 改唯讀 `connect()` 且 `lock=False`；`due_event_ids()` 與 `option_rows` 合併單一查詢；`_sweep_for_read()` 0.5 秒同秒合併；調整 `ANYIO_THREADPOOL_TOKENS=128`、改用 `pydantic_core.to_json` 序列化並支援 `UVICORN_WORKERS`。 |
| Wave 2 | `fb9465147a2e9c7c76484b86cbdbd870b7b07e35` | 加入 `public_catalog_fingerprint()` 與 `_get_public_catalog()`，重用 200+ 公開活動與主辦摘要快取，消除每請求 200 次字典重組與重複序列化；`deploy/gcp/setup-acceptance.ps1` 隔離壓測服務調整為 `2 vCPU / 2GiB`、`UVICORN_WORKERS=2`、`containerConcurrency=120` 並支援 `-PerformanceMinInstances`。 |
| Wave 3 | `8dfd6fbe9172dce27dbd3127decfe522e4a2c120` | 新增獨立 `REPEATABLE READ` `snapshot_engine`（免除每請求重設交易隔離層級）；輕量化 `ev_fp`（移除 `VARCHAR(5000)` `description` 等大欄位 `CRC32`）；以 `session_user_with_flags()` 的 `EXISTS(...)` 取代 9-way `UNION ALL`，無報名/通知紀錄會員 `/api/state` 最低僅 1 次主鍵查詢；正式環境加入 `0.25s` `public_catalog_fingerprint` 合併檢查。 |
| Wave 4 | `2651684eeafd21bc53767f8811e71acae8a5af11` | `code/backend/app/main.py` 加入 `GZipMiddleware(minimum_size=1024, compresslevel=4)`，消除 213.6 KB 未壓縮 JSON 於 200 RPS 造成的客戶端 ~342 Mbps 下行頻寬飽和；並將隔離服務連線池設為 `DB_POOL_SIZE=8`、`DB_MAX_OVERFLOW=4`、`DB_SNAPSHOT_POOL_SIZE=12`、`DB_SNAPSHOT_MAX_OVERFLOW=4`。 |

## 2. 瓶頸根因演進對照（`db-f1-micro` vs 暫時升規 `db-custom-2-4096` + GZip）

| 階段 / 服務名 | 資料庫規格 | 關鍵發現與瓶頸根因 | PF-01 | PF-02 |
| --- | --- | --- | --- | --- |
| 基線 `scale2` / `scale4`（`56902c8`） | `db-f1-micro` | `429`: `56,220` / `54,762`；逾時: `3,780` / `5,238`；`0/60,000` 成功。 | `FAIL` | `FAIL` (`0/60`) |
| `pfopt2`（Wave 1、`a83db38`） | `db-f1-micro` | 單 vCPU/單 worker Python 重建 200 筆字典於 ~33 RPS 飽和（`429: 56,670`、`503: 408`、`5/50` 發布）。 | `FAIL` | `FAIL` |
| `pfopt4`（Wave 2、`fb94651`） | `db-f1-micro` | 自動擴容＋9-way `UNION ALL`＋`VARCHAR(5000)` `CRC32` 觸發 `30,637 queries/min` 與 `Page cleaner` 停頓，`0/50` 發布。 | `FAIL` | `FAIL` |
| `pfopt5`（Wave 3、`8dfd6fb`，預熱 4 台） | `db-f1-micro` | 快取命中 `/api/state` 降至 `q=0`、`app=2.96ms`；升載至 `178 RPS`（`18:40:22Z`）仍 `p50=0.01s, max=0.12s`，但 `18:40:23Z` 耗盡 `f1-micro` 共享 CPU 爆發額度遭 hypervisor 硬節流於 `~0.20–0.24 vCPU`，造成 `TimeoutError`（`503: 4,273`、`429: 53,862`、`4/50` 發布）。 | `FAIL` | `FAIL` (`0/60`) |
| `pfopt6`（Wave 3 + 池調優，暫時升規） | `db-custom-2-4096` | Cloud Run 全數成功（`hold state={'200': 59,961}, publish={'201': 50}`，零 429/503，`P50=15.9ms`、`P95=70.8ms`），`PF-02` `60/60` 通過、發布 `50/50` 通過；僅因未壓縮 JSON 單筆 `213,638 bytes` 撐爆客戶端下行頻寬導致 Go 讀 body 逾時。 | `FAIL` | **`PASS` (`60/60`)** |
| **`pfopt7`（Wave 4、`2651684` + GZip）** | **`db-custom-2-4096`** | **PF-01／02 雙雙滿分通過。** `60,050` 筆維持期操作零錯誤、零逾時，查詢 `P95 = 0.115s–0.118s`，Cloud Run CPU 峰值 `30.2%`、Cloud SQL CPU 峰值 `48.3%`。 | **`PASS`** | **`PASS` (`60/60`)** |

> 註：經使用者核准後暫時將隔離資料庫 `joinpal-final-qa-db` 升規至 `db-custom-2-4096`（2 專用 vCPU / 4 GB RAM）完成壓測與復原驗收，所有雲端測試結束後已立即降回 `db-f1-micro`，並確認所有 `-PerformanceRun` 服務皆已調回 `0` 最小執行個體（淘汰失敗實驗服務 `pfopt4..pfopt6` 與超時啟動服務 `st300r2/b` 亦已刪除）。

## 3. Cloud PF-01／PF-02 正式驗收數據（`2651684`）

| 驗收輪次（`run_id`） | 階段 | `list`（24,000） | `search`（18,000） | `detail`（18,000） | `publish`（50） | `PF-02`（60 瀏覽器） | Cloud Run / SQL 峰值 | 結論 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `pfopt7` ([報告](JoinPal-PF-01-02-local-20261213-102204-a6b75f.md)) | 優化後正跑 | 24,000/24,000 ok, `P95=0.115s` | 18,000/18,000 ok, `P95=0.118s` | 18,000/18,000 ok, `P95=0.117s` | 50/50 (`200→250`), `P95=0.394s` | **60/60**（`189–2,353ms`），DB `60/60` | Ingress `P50=20.0ms`/`P95=84.4ms`；Run CPU `30.2%`；SQL CPU `48.3%`、Mem `40.5%` | **`PASS`** |
| `pfclose1` ([報告](JoinPal-PF-01-02-local-20261213-122522-7eca87.md)) | ST-06 壓測後乾淨資料結案 | 24,000/24,000 ok, `P95=0.105s` | 18,000/18,000 ok, `P95=0.108s` | 18,000/18,000 ok, `P95=0.109s` | 50/50 (`200→250`), `P95=0.452s` | **60/60**（`196–2,866ms`），DB `60/60` | Ingress `P50=23.0ms`/`P95=78.9ms`；Run CPU `31.8%`；SQL CPU `52.0%`、Mem `51.8%` | **`PASS`** |

## 4. Cloud ST-05／ST-06 混合負載階梯結果（`2651684`）

- 規格設定：Cloud Run 4 台預熱/上限 4 台（2 vCPU / 2GiB、`concurrency=120`、`UVICORN_WORKERS=2`、`DB_POOL_SIZE=8/4`、`DB_SNAPSHOT_POOL_SIZE=12/4`）、Cloud SQL `db-custom-2-4096`。
- 角色配比：參與者 80%（`snapshot` 50%、`notifications` 30%、`apply` 15%、`self-checkin` 5%）／主辦 20%（`snapshot` 60%、`review` 30%、`manual-checkin` 10%）。

| 階級 / 輪次（`run_id`） | 狀態 | 維持期總請求 | 失敗數（率） | 整體 `P95` | 吞吐（RPS） | 7/7 SQL 對帳 | ST-06 恢復持續成功 | Run CPU / SQL CPU / SQL Mem | 備註 |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | --- | --- |
| `100` 人 R1 (`st100r1`, [報告](JoinPal-ST-05-06-CLOUD-local-20261213-103331-5db18b.md)) | `PASS` | 7,764 | 0 (0.00%) | 0.125s | 25.88 | `7/7 true`（通知 `2,290/2,290`） | 30.875s | 9.3% / 24.9% / 42.4% | 300s 完整 |
| `100` 人 R2 (`st100r2`, [報告](JoinPal-ST-05-06-CLOUD-local-20261213-104306-d3f523.md)) | `PASS` | 7,752 | 0 (0.00%) | 0.141s | 25.84 | `7/7 true`（通知 `2,300/2,300`） | 30.890s | 9.1% / 33.4% / 44.2% | 300s 完整 |
| `100` 人 R3 (`st100r3`, [報告](JoinPal-ST-05-06-CLOUD-local-20261213-105246-df7153.md)) | `PASS` | 7,749 | 0 (0.00%) | 0.125s | 25.83 | `7/7 true`（通知 `2,302/2,302`） | 30.671s | 9.5% / 26.9% / 46.7% | 300s 完整；**100 人 3/3 通過** |
| `200` 人 R1 (`st200r1`, [報告](JoinPal-ST-05-06-CLOUD-local-20261213-110222-9099b8.md)) | `PASS` | 15,424 | 0 (0.00%) | 0.203s | 51.41 | `7/7 true`（通知 `4,610/4,610`） | 30.797s | 15.0% / 53.1% / 49.1% | 300s 完整 |
| `200` 人 R2 (`st200r2`, [報告](JoinPal-ST-05-06-CLOUD-local-20261213-111156-a5612a.md)) | `PASS` | 15,384 | 0 (0.00%) | 0.234s | 51.28 | `7/7 true`（通知 `4,566/4,566`） | 30.750s | 14.3% / 62.2% / 51.6% | 300s 完整 |
| `200` 人 R3 (`st200r3`, [報告](JoinPal-ST-05-06-CLOUD-local-20261213-112133-ac1f7a.md)) | `PASS` | 15,365 | 0 (0.00%) | 0.218s | 51.22 | `7/7 true`（通知 `4,577/4,577`） | 30.828s | 14.0% / 58.2% / 53.9% | 300s 完整；**200 人 3/3 通過** |
| `300` 人 R1 (`st300r1`, [報告](JoinPal-ST-05-06-CLOUD-local-20261213-113110-101431.md)) | `PASS` | 22,273 | 0 (0.00%) | 0.797s | 74.24 | `7/7 true`（通知 `6,635/6,635`） | 31.063s | 19.8% / **91.5%** / 55.5% | `snapshot P95=1.109s` |
| `300` 人 R2 (`st300r2c`, [報告](JoinPal-ST-05-06-CLOUD-local-20261213-121009-bc3cfa.md)) | `FAIL` | 3,277 | 76 (2.32%) | 7.765s | 55.66 | `7/7 true`（通知 `1,000/1,000`） | 30.985s | 15.3% / 71.6% / 50.3% | **第 58.875s 觸發 `rolling_30s_fail_rate_at_least_5_percent` 停測**（76 筆 `snapshot` 10s 逾時）；首次探測 `3.547s` 成功 |
| `300` 人 R3 (`st300r3`, [報告](JoinPal-ST-05-06-CLOUD-local-20261213-121552-56c406.md)) | `PASS` | 22,076 | 0 (0.00%) | 0.937s | 73.59 | `7/7 true`（通知 `6,536/6,536`） | 30.953s | 19.9% / **88.2%** / 51.1% | 同階補測；`snapshot P95=1.391s` |

- **階梯判定**：
  - **最高已驗證穩定階**：**200 人（`3/3` 輪穩定、零失敗、`P95` 中位數 `0.218s`、範圍 `0.203s–0.234s`、中位數吞吐 `51.28 RPS`）**。
  - **第一個未達門檻階**：**300 人（`2/3` 穩定、`1/3` 不穩定；Cloud SQL 2 vCPU CPU 達 `88.2%–91.5%`，第 2 輪於 `58.875s` 觸發 30 秒滑動失敗率 >= 5% 停測）**。依測試計畫於 300 人停止攀升。
  - **ST-06 恢復驗收 `PASS`**：首次超標輪（`st300r2c`）卸載後 `3.547s` 完成首次恢復探測、`30.985s` 達成持續恢復（無需人工介入），`7/7` 資料一致性對帳全部通過；壓測後乾淨資料 `pfclose1` PF-01／02 複跑亦全面 `PASS`。

## 5. SYS-04 每日自動備份與本機完整回歸確認

- **SYS-04 每日自動備份**：台北時間 2026-12-13 04:00 排程備份（`ID 1797105600000`，`2026-12-12T20:00:00.000+00:00`）狀態為 **`SUCCESSFUL`**。
- **資料庫降回**：所有雲端驗收完成後，`joinpal-final-qa-db` 已降回 `db-f1-micro` 且狀態為 `RUNNABLE`；所有 `joinpal-final-qa-pf-*` 服務皆已清零 `minScale`。
- **最終本機完整回歸（`2651684`，[報告](JoinPal-LOCAL-INTEGRATION-local-20261213-123726-051944.md)）**：
  - 前端單元（UT-01～03）：`73 passed`（結束碼 0）
  - 前端 build：`PASS`（結束碼 0）
  - 後端單元與隔離（UT-04）：`56 passed`
  - 資料庫 Schema（IT-12）：`5 passed`
  - 後端 MySQL 8.4／Mailpit 整合：`342 passed`
  - Wave 1 已通過本機 `SYS-03`（[報告](JoinPal-SYS-03-local-20261213-014011-530e3d.md)）與 `ST-04`（[報告](JoinPal-ST-04-local-20261213-014122-cfa88a.md)）。
