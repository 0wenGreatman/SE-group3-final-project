# SYS-01 雲端部署驗收

**PASS（依本次指定的公開站環境）**

- 驗收時間為 2026-12-08 19:41–21:31（台灣時間）。使用 Chrome 158 開啟郵件連結，並以 Playwright 的 Headless Chrome 158 驗證通知頁。
- 測試站為 [JoinPal 公開站](https://joinpal-public-wsi3qkhqva-de.a.run.app/#/)，使用 Cloud Run 和 Cloud SQL MySQL。原 Issue 指定隔離環境，本次依確認改用公開站，使用專用測試帳號及帶有 SYS-01 標記的活動。
- 註冊、報名及通知使用 `joinpal-public-ci-48051277879-1`，commit `52a953ba0526fc9724f1a6a8ec85358aa6f7e0dc`。重啟驗證使用相同映像及執行設定的新修訂 `joinpal-public-sys01-1208200259`。後續 Gmail 密碼重設與註冊連結重用驗證使用自動部署更新後的 `joinpal-public-ci-48062280470-1`，commit `e9734e53390b4ffea1f2e2909ceb064334df2da3`。 [初始部署](https://github.com/0wenGreatman/SE-group3-final-project/actions/runs/48051277879) · [後續部署](https://github.com/0wenGreatman/SE-group3-final-project/actions/runs/48062280470)

| 驗收項目 | 實際結果 |
|---|---|
| 部署與安全設定 | React 靜態檔與 API 同源並透過 HTTPS 提供。`/api/health` 回 HTTP 200，回報 `database: mysql`。匿名狀態的 `devTools` 為 `false`。登入 Cookie 帶有 `HttpOnly`、`Secure`、`SameSite=Lax`。 |
| Gmail 註冊與驗證 | 主辦及會員均在受控 Gmail 信箱收到驗證信，經公開站完成驗證。另用同一信箱的測試別名補驗一次性連結，21:30 首次開啟成功，約 10 秒後於無痕視窗重開遭拒。 |
| Gmail 密碼重設 | 首封連結過期後重新申請，20:56 成功排入寄送。信件在受控 Gmail 實際收件，21:09 在公開站完成重設。同一重設連結在有效期內重用遭拒，原測試密碼失效，21:16 以新密碼登入成功。 |
| 活動與站內通知 | 主辦發布手動審核活動，會員查到活動並送出報名，狀態為 `PENDING`。主辦核准後狀態為 `APPROVED`。會員保持通知頁開啟，畫面自動出現「報名已核准」。 |
| 重啟後資料保留 | 20:04 將流量切到由相同映像啟動的新修訂版，健康檢查通過。20:05 主辦及會員重新登入，核對同一活動與同一筆核准報名；會員仍能查到原通知。21:18 再於後續 CI 修訂複查，資料仍可查詢。 |

## 去敏證據

| 台灣時間 | 公開站紀錄 |
|---|---|
| 19:55 | 兩個測試帳號註冊皆回 HTTP 201。 |
| 19:59:16、19:59:23 | 兩次 `POST /api/auth/verify` 皆回 HTTP 200。 |
| 20:02:19 | 主辦核准報名。會員通知頁未重新整理即出現核准通知。 |
| 20:04:37 | 新啟動的同映像修訂版接收 100% 流量。 |
| 20:05:00 | 主辦及會員登入均回 HTTP 200，資料比對一致。 |
| 21:09:10、21:10:39 | `POST /api/auth/reset-password` 首次成功回 HTTP 200，重用回 HTTP 400。 |
| 21:16:43 | 以新密碼登入，`POST /api/auth/login` 回 HTTP 200。 |
| 21:30:17、21:30:28 | 註冊驗證首次成功回 HTTP 200，無痕重開回 HTTP 400。 |

- 活動 ID `320a7214-9515-427c-b987-82927834c202`
- 報名 ID `f78ff6bb-3629-4a3b-8fe9-c804f1946233`
- 核准通知 ID `a8da7053-8cbc-470d-9303-6bd21379d53f`

各功能檢查通過，未發現需修改程式的缺陷。 [Issue #65](https://github.com/0wenGreatman/SE-group3-final-project/issues/65)

重跑驗收可使用 [SYS-01 程式與操作說明](../../tests/README.md#sys-01-雲端部署驗收)。
