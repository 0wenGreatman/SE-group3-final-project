# JoinPal PR #79 修正版複審

2026-12-12（Asia/Taipei）。比對先前審查的 `7caca16` 與新提交 `c7cd4e78bf77f5bd8ea62a97566b09d1b333a3c0`。驗證使用隔離的 PR 副本，依 `main` 基線 `9187fa4` 套用 PR 變更。**原報名漏列修正已通過，Windows runner 仍有兩個實測失敗，PR 保持開啟。** [PR #79](https://github.com/0wenGreatman/SE-group3-final-project/pull/79)

## 驗證

- CI 後端與前端測試及 build 都通過。 [GitHub Actions](https://github.com/0wenGreatman/SE-group3-final-project/actions/runs/48984399745)
- Windows 本機隔離 MySQL／Mailpit 的快照、報名、撤銷邀請及 repository 回歸共 51 項通過，包含原本以活動 ID 的另一種大小寫成功報名後，快照須讀回該筆的重現，以及修正版新增的標準活動 ID、候補順位與隱藏歷史測試。執行 ID `local-20261212-224042-e5117b`。 [後端日誌](../test-runs/pr79-review-c7cd4e7/review-code/output/test-runs/local-20261212-224042-e5117b/04.log)
- Windows 使用兩個 Uvicorn worker 正常退出時，worker 結束且同一個埠可再次啟動。模擬停止後埠仍被占用的情境，runner 也有記錄 `BLOCKED`。擴充的本機 Windows 測試結果為 2 通過、2 失敗、1 跳過。第一次受限環境測試的正常退出結果未採用，由已獲 Windows 程序操作權限的隔離重跑取證。已確認本次使用的測試埠均釋放。 [Windows 驗證原始日誌](../test-runs/pr79-review-c7cd4e7/windows-retest-verified.log)

## 實測失敗

1. **supervisor 先退出時，Windows 子程序仍占用測試埠。** 以兩個 worker 啟動測試實例，等兩個 worker 均已開始後終止本次 supervisor，再離開 runner context。兩個 worker 仍在，埠仍可連線，runner 只留下 `BLOCKED` 紀錄。現有測試明確跳過 Windows 的 supervisor 先退出路徑。可在啟動時建立本輪程序所有權，例如以 Windows Job Object 或等效機制保留清理本輪 worker 的能力。 [PR 留言](https://github.com/0wenGreatman/SE-group3-final-project/pull/79#discussion_r4898988512)
2. **埠被占用時會誤判新一輪已就緒。** 第一個測試服務已在同一 loopback 埠提供健康檢查。啟動第二個 runner 時，它的新服務尚未寫入啟動 PID 檔即回報 ready，使用的是舊服務的健康回應。啟動階段應檢查占用或確認健康回應來自本輪實例，並在開始測試前回報 `BLOCKED`。 [PR 留言](https://github.com/0wenGreatman/SE-group3-final-project/pull/79#discussion_r4898988514)

[兩個 Windows 重現程式](../test-runs/pr79-review-c7cd4e7/review-code/tests/backend/test_pr79_windows_review_repro.py) · [Issue #72 複審取證](https://github.com/0wenGreatman/SE-group3-final-project/issues/72#issuecomment-7653928637)
