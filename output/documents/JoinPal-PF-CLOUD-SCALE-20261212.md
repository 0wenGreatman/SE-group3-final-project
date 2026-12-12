# JoinPal PF-01／02 隔離雲端擴容對照

依測試計畫 v1.4，兩輪均使用應用程式基線 `b023d4af66afa147587c2d4071ce590cd1ffbf17` 和相同映像 digest。每個執行個體維持 1 vCPU、512 MiB，併發上限 512。兩輪用等價的合成會員與活動資料，Schema 各自獨立，共用原隔離 Cloud SQL 執行個體。部署冒煙都通過。 [兩台設定](JoinPal-SMK-cloud-smoke-20261212-230503-49515b.md) · [四台設定](JoinPal-SMK-cloud-smoke-20261212-230652-32d7d5.md)

在本機先用 Go 1.27.5 的獨立程序校驗固定發送節奏。Loopback 端點用 250 ms 固定延遲回傳 200 筆合成資料，30 秒 6,000／6,000 筆收到正確回應，逐秒均為 200 筆。這項校驗只檢查發送工具。正式輪次另用獨立 Playwright 程序執行 60 個 Chrome 工作階段。 [校驗結果](../test-runs/pf-arrival-calibration-20261212-230649/calibration.json)

| 隔離服務 | 最大執行個體 | 正式輪狀態 |
| --- | ---: | --- |
| `joinpal-final-qa-pf-scale2` | 2 | PF-01、PF-02 均 `FAIL`。60,000 筆查詢全數送出，0 筆在客戶端完成；56,220 筆 429。 [基準輪](JoinPal-PF-01-02-local-20261212-230727-7895e5.md) |
| `joinpal-final-qa-pf-scale4` | 4 | 執行中 |
