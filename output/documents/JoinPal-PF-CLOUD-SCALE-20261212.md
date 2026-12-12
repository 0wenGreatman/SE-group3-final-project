# JoinPal PF-01／02 隔離雲端擴容對照

依測試計畫 v1.4，兩輪均使用應用程式基線 `b023d4af66afa147587c2d4071ce590cd1ffbf17` 和相同映像 digest。每個執行個體的 App 容器維持 1 vCPU、512 MiB，併發上限 512。兩輪用等價的合成會員與活動資料，Schema 各自獨立，共用原隔離 Cloud SQL 執行個體。部署冒煙都通過。 [兩台設定](JoinPal-SMK-cloud-smoke-20261212-230503-49515b.md) · [四台設定](JoinPal-SMK-cloud-smoke-20261212-230652-32d7d5.md)

在本機先用 Go 1.27.5 的獨立程序校驗固定發送節奏。Loopback 端點用 250 ms 固定延遲回傳 200 筆合成資料，30 秒 6,000／6,000 筆收到正確回應，逐秒均為 200 筆。這項校驗只檢查發送工具。正式輪次另用獨立 Playwright 程序執行 60 個 Chrome 工作階段。 [校驗結果](../test-runs/pf-arrival-calibration-20261212-230649/calibration.json)

| 隔離服務 | 最大執行個體 | 正式輪狀態 |
| --- | ---: | --- |
| `joinpal-final-qa-pf-scale2` | 2 | PF-01、PF-02 均 `FAIL`。60,000 筆查詢全數送出，0 筆在客戶端完成；56,220 筆 429。 [基準輪](JoinPal-PF-01-02-local-20261212-230727-7895e5.md) |
| `joinpal-final-qa-pf-scale4` | 4 | 60,000 筆查詢全數送出，0 筆在客戶端完成；52,207 筆 429。39 個瀏覽器就緒，為初跑診斷。 [4 台初跑](JoinPal-PF-01-02-local-20261212-231715-859488.md) |
| `joinpal-final-qa-pf-scale4r` | 4 | PF-01、PF-02 均 `FAIL`。60 個瀏覽器就緒，60,000 筆查詢全數送出，54,762 筆 429，其餘逾時。 [同條件補跑](JoinPal-PF-01-02-local-20261212-234151-068a72.md) · [部署冒煙](JoinPal-SMK-cloud-smoke-20261212-234118-efa5f4.md) |

兩組設定的實際 active 數會隨流量變動。在取樣分鐘內，2 台設定觀察到 3～4 個 active，4 台初跑觀察到 4～8 個 active。Google Cloud 說明突波期間可短暫超過修訂版上限，因此本報告以設定值命名各輪，並保留實際觀測。 [Cloud Run 擴容文件](https://docs.cloud.google.com/run/docs/about-instance-autoscaling#exceeding_maximum_instances_due_to_traffic_spikes)

兩輪的 Cloud Run 分段指標均顯示，HTTP 200 樣本在 App 容器內花費的時間遠大於在 Cloud Run 路由等待接手的時間。2 台設定的標記查詢，伺服器最終回 200 的延遲中位數為 271 秒。這批查詢在客戶端已達 10 秒逾時上限，未達 3 秒驗收線。Cloud SQL 全域連線數單點未達上限，既有資源未啟用逐查詢統計，App 邏輯、SQL 執行與連線池等待的耗時還無法分開。 [Cloud Monitoring 分段指標](https://docs.cloud.google.com/run/docs/troubleshooting#latency-spikes-and-slow-responses)

4 台補跑的第一個修訂版未通過 App 啟動探針，當時未施加 PF 負載。使用同一映像、SQL schema、資源及 4 台上限重新建立修訂版，加入驗收用重試標記以確實觸發部署。新修訂版的三項部署冒煙皆通過。 [原部署探針摘要](../test-runs/scale4r-deploy-20261212-2338/startup-summary.json)

## 同條件結果

| 觀測項目 | 最大 2 台 | 最大 4 台 |
| --- | ---: | ---: |
| 通知瀏覽器就緒 | 60/60 | 60/60 |
| 維持期查詢送出 | 60,000/60,000 | 60,000/60,000 |
| 查詢回 HTTP 429 | 56,220 | 54,762 |
| 查詢逾時 | 3,780 | 5,238 |
| 客戶端成功查詢 | 0 | 0 |
| 已發布活動 | 0/50 | 0/50 |
| 5 秒內出現的通知 | 0/60 | 0/60 |

查詢 429 少 1,458 筆，逾時多 1,458 筆，維持期成功數沒有提高。客戶端每秒實送，2 台基準輪為 200 筆，4 台補跑為 198～203 筆，中位數 200。兩個設定的 PF-01 與 PF-02 判定都為 `FAIL`。GCP 的分段時間把主要等待定位到 App 接手之後。MySQL 工作階段單點觀測有查詢正在執行，尚未量得單一 HTTP 請求在 SQL 與 App 連線池各耗時多少。

4 台正式補跑的 Cloud Monitoring 維持期觀測為 4 個 active 執行個體。後四個一分鐘快照顯示，active 執行個體的最高同時處理請求數平均達 512。HTTP 200 樣本的每分鐘 App 容器內處理平均約 24～256 秒，Cloud Run 排隊平均約 0.10～4.53 秒。分段統計涵蓋該修訂版所有返回 200 的請求，包含瀏覽器背景輪詢。 [4 台正式補跑 Cloud Monitoring](../test-runs/local-20261212-234151-068a72/gcp-metrics.json)
