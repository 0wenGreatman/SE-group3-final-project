# JoinPal PR #79 修正版複審

2026-12-13（Asia/Taipei）。本輪複審提交為 `f83fac248c9b22a39ffaa9e02fa7d9cc415c2150`。測試使用以共同基線 `9187fa4` 套用 PR 差異的獨立副本。**先前兩項 Windows 重現通過。本輪另重現一項啟動競合，PR 保持開啟。** [PR #79](https://github.com/0wenGreatman/SE-group3-final-project/pull/79)

## Windows 回歸

- PR 的四項程序測試及先前兩項獨立重現共 6 項通過。包含 supervisor 確認退出之後的 worker 清理、正常退出後同埠再啟動、測試埠在啟動前已占用時回報 `BLOCKED`，以及停止後仍被占用的回報。 [六項測試日誌](../test-runs/pr79-review-f83fac2/windows-retest-verified.log)
- 額外測試在埠預檢完成後、Uvicorn 綁定前，由獨立 loopback HTTP 服務取得該埠並提供標準健康回應。新版 `app_server` 在自有 worker 尚未產生 PID 檔時回傳可執行命令，直到清理階段才回報 `BLOCKED`。應在執行案例前驗證健康回應來自本輪實例，或讓 runner 在啟動過程持有監聽 socket。重現使用專用測試埠，結束時確認埠已釋放。 [競合重現程式](../test-runs/pr79-review-f83fac2/review-code/tests/backend/test_pr79_startup_race_review.py) · [失敗日誌](../test-runs/pr79-review-f83fac2/windows-startup-race.log) · [PR 行內留言](https://github.com/0wenGreatman/SE-group3-final-project/pull/79#discussion_r4899391197)

## 合併前狀態

- 遠端 `main` 為 `34296b5c6dc21c31dc33f03a6fef2c64ea81679b`，共同基線為 `9187fa4`。使用 `git merge-file --diff3 -p` 以兩側檔案和共同基線作三方驗證，`tests/run_person_b.py`、`tests/README.md` 各出現一處衝突。整合時需保留主線的 ST-05／06 診斷入口和使用說明。
- 查核時，GitHub 未回傳 `f83fac2` 的 pull_request 或 push Actions 執行結果，commit status 清單為空。Windows 本機測試結果已留存。

[PR 複審](https://github.com/0wenGreatman/SE-group3-final-project/pull/79#pullrequestreview-6314002179) · [#72 驗證紀錄](https://github.com/0wenGreatman/SE-group3-final-project/issues/72#issuecomment-7655395280)
