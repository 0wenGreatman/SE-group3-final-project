# JoinPal PR #79 合併前審查

2026-12-12（Asia/Taipei）。審查 `main` 基線 `9187fa4c24c243cedca11f82088505202eb32e46` 與 PR head `7caca16ecbfc6f6abfee74cb6382bb3808f4d79b`。**合併條件尚未達成，PR 保持開啟。** [PR #79](https://github.com/0wenGreatman/SE-group3-final-project/pull/79) · [#75](https://github.com/0wenGreatman/SE-group3-final-project/issues/75)

## 已重現的回歸

1. **報名成功後，參與者的快照會漏掉報名。** 在隔離 MySQL 用活動 ID 的大寫形式報名，API 回 HTTP 201，`registration` 留有該筆。舊查詢使用 MySQL 的不分大小寫比對，會在 `/api/state` 查回該筆。PR 以 Python 的精確字串比較篩選會員自己的報名，漏掉同一筆。修正需涵蓋已存在的大小寫變體，例如由 SQL 按活動主表的 ID 對齊後再篩選。 [變更位置](https://github.com/0wenGreatman/SE-group3-final-project/blob/7caca16ecbfc6f6abfee74cb6382bb3808f4d79b/code/backend/app/repositories/snapshot.py#L99-L107) · [重現程式](../test-runs/pr79-review-7caca16/review-code/tests/backend/test_pr79_review_repro.py) · [失敗日誌](../test-runs/pr79-review-7caca16/review-code/output/test-runs/local-20261212-203631-770ec2/05.log)
2. **Windows 多 worker runner 退出後仍留有監聽程序。** 用 PR 的 `app_server` 啟動兩個 Uvicorn worker，服務運行時健康檢查為 200。退出 context 後 supervisor 已離開，兩個 worker 仍在同一測試埠回 HTTP 200。這會影響下一輪啟動與取證。修正應驗證 supervisor、子程序和測試埠都已釋放。本次重現另行清理了觀察到的子程序。 [runner 清理](https://github.com/0wenGreatman/SE-group3-final-project/blob/7caca16ecbfc6f6abfee74cb6382bb3808f4d79b/tests/run_person_b.py#L17-L47) · [Windows 重現原值](../test-runs/pr79-review-7caca16/windows-worker-review.json)

新部署開關允許多 worker，每個 worker 可保留 15 條 MySQL 連線。依 Railway 部署文件的 30 條上限，四個 worker 的池容量達 60 條。啟用多 worker 的部署需依資料庫連線預算設定 worker 及池容量，並留出其他連線的空間。預設部署仍採 1 worker。 [部署開關](https://github.com/0wenGreatman/SE-group3-final-project/blob/7caca16ecbfc6f6abfee74cb6382bb3808f4d79b/deploy/app/start.py#L32-L39) · [Railway 配置](https://github.com/0wenGreatman/SE-group3-final-project/blob/7caca16ecbfc6f6abfee74cb6382bb3808f4d79b/deploy/app/README.md#L67-L77)

## 驗證

- GitHub Actions 的後端與前端工作皆成功。PR 事件的部署工作為跳過。 [CI](https://github.com/0wenGreatman/SE-group3-final-project/actions/runs/48964551236)
- 本機使用獨立 PR 副本與 Docker Compose MySQL 8.4／Mailpit。既有與新增的快照、報名、撤銷邀請及 repository 測試 49 項通過。獨立的大小寫報名讀回重現 1 項失敗。前兩次預備嘗試因副本套用路徑及 pytest import 路徑而無有效結果，修正後以 `local-20261212-203631-770ec2` 取證。 [既有測試日誌](../test-runs/pr79-review-7caca16/review-code/output/test-runs/local-20261212-203631-770ec2/04.log) · [#72 驗證紀錄](https://github.com/0wenGreatman/SE-group3-final-project/issues/72#issuecomment-7651718202)
- 正式 Windows PF-01 仍待取證。PR 內容所附 macOS 數據是效能診斷結果。 [測試計畫](JoinPal-TEST-PLAN.md)
