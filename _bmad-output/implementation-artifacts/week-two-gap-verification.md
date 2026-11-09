# 第二週缺口補完：本機驗證紀錄

日期：2026-11-10。分支：`codex/week-two-gap-completion`。規格：[spec-week-two-gap-completion.md](spec-week-two-gap-completion.md)。

本次只修改本機程式並本機合併歷史，未 push、部署或合併遠端 PR，未寄送真實 Gmail。未改動既有 `code/database/hello.txt` 刪除及 swipe proposal。真實串接驗收使用 5173／8000 與獨立 browser-test 資料庫。

## 實作及整合

- 活動邀請精確 Email／會員 ID 預覽回傳 `{id, nickname}`，確認僅提交 `{userId}`；伺服器重新檢查主辦權限、目標帳號狀態及資格。
- Admin 專用頁面與後端 guard；精確查詢、選填性別／生日修正、必填原因及明確確認、實際改變至少一欄、同交易最小稽核紀錄。一般會員及無效 Admin 不可操作，不提供角色授權 API／demo 自動晉升。
- `api_rolling_gate`、`api_rolling_attempt` 為可重跑的新增資料表。跨工作程序列鎖處理房碼 60 秒內第 5 次錯誤後 300 秒鎖定、Email／用途 120 秒間隔及每滾動一小時 3 次、寄信來源 IP 每滾動 60 秒 15 次。
- 房碼錯誤先提交計數，再回傳通用拒絕；成功及未授權不計為錯誤。寄信受限不更動舊 token 或 outbox；註冊配額受限不留下帳號。
- 通知使用約 2 秒專用端點輪詢，避免輪詢重疊，15 秒全狀態刷新保留。單筆／全部已讀以各操作的待完成集合處理失敗，不回復整份 app snapshot；較慢全狀態回覆不覆蓋較新的通知。請求逾時 10 秒。
- 保留 Profile、調查及 auth route-only key；探索四種排序、狀態篩選、預設排除已結束，已報名者仍可讀已結束活動。SCHEDULED 為即將開放報名。

本機歷史：

| 項目 | Commit |
| --- | --- |
| 規格基準 | `31bce81fa2e9375ef5e1869e0b3336fce9dccfbc` |
| 缺口主要後端實作 | `c407cc41cb6eaa9319ea886206503c2cc820e343` |
| PR 18 精確 head | `a045b5f2910816de17ee3927396680c64f18d9a4` |
| PR 18 本機 merge | `b6b96354f8c25e9652d548bdf9d3b9375e5311d7` |
| PR 19 精確 head | `1742552b4e79c0d54b45505dc81f1f90f1f773db` |
| PR 19 本機 merge | `4ab828f14bdb9e5f00dfaf0dde5df155d62a1296` |

最終前端接線、PR 18 回滾強化及審查修正，以本文件所在的最後本機提交為準；兩個 PR head 均已核對為分支歷史的祖先。

## 自動驗證

下表為全部審查修正完成後重新執行的完整結果。

| 命令 | 結果 |
| --- | --- |
| 後端 `.venv/Scripts/python -m pytest -q` | **118 passed**，88.81 秒；1 個既有 Starlette TestClient/httpx 棄用警告 |
| 前端 `npm test` | **25 passed** |
| 前端 `npm run test:browser` | **19 passed**，30.0 秒；獨立 5184 Vite、headless Chromium、攔截 API |
| 前端 `npm run build` | **passed**，Vite 2.18 秒 |
| `git diff --check` | **passed** |

完整回歸前也執行了審查修正的相關測試：

| 命令 | 結果 |
| --- | --- |
| `.venv/Scripts/python -m pytest tests/test_week_two_gaps.py -q` | **36 passed**，20.53 秒；1 個既有 TestClient/httpx 棄用警告 |
| `npx playwright test tests/browser/week-two-gaps.spec.js` | **12 passed**，20.0 秒 |

新增覆蓋：Email 小寫正規化後 binary 比較與限流鍵一致，重音 Email／會員 ID 不誤配；房碼 numeric／null／list／object／boolean 值計入已驗證帳號錯誤、未授權不計、變更房碼仍嚴格驗證；有界清理的 3599／3600 秒視窗、299／300 秒封鎖、跳過已鎖 gate、並行寫入不重置活躍視窗、遺留表形狀升級及從不再使用的未知 Email 回收；本人／外人通知的精確內容、invitationId 與已讀持久化；失敗 focused request 不壓掉慢全狀態的新資料、晚到 focused 回覆不覆蓋較新全狀態／不同身分、新活動邀請在到達期限內取得接受／拒絕控制；Admin 儲存後同步伺服器回傳的兩欄值，下一次提交不覆寫另一 Admin 的介入修正。

新清理使用 `cleanup_after` 欄位及索引，舊安裝須再次執行可重跑的 additive migration。每次最多處理 8 個 gate、每 gate 32 個一小時前嘗試，清理交易先完成才開房碼業務交易，不同時占用兩條房碼請求連線。

後端測試只建立／移除隨機 `joinpal_test_<uuid>` disposable MySQL 資料庫，SMTP 由 conftest 固定本機 Mailpit。沒有執行 schema 的破壞性 prologue。

新增 `test_week_two_gaps.py` 覆蓋預覽後 Email 被另一帳號取得、目標停權及主辦資格重驗；Admin 最小投影、非 Admin／未驗證／停權拒絕、未知欄位及缺原因／確認拒絕、Unicode 原因長度、真實非未來生日與未滿 18 歲更正、稽核失敗交易回滾；房碼滾動 60 秒與 299／300 秒界線、並行第 5 次、活動／調查共用鎖、帳號隔離與成功不計錯誤；Email 119／120、239／240、3599／3600 秒界線、未知 Email 與用途分開、共用 IP 59／60 秒界線、標頭偽造無效、跨 Service 實例並行限額、註冊回滾、換 Email 共用 IP gate、重跑 migration 保留資料。

通知單元測試驗證重疊操作、單筆成功與全部失敗、身分切換後舊操作失效。瀏覽器測試驗證新通知自動可見（斷言 **小於 5000 ms**）、不以每次通知輪詢發全狀態要求、外人通知不可見、失敗輪詢恢復、等待中的已讀跨刷新保留、並行成功不被失敗撤回、舊身分回應不復活私人資料、慢全狀態回覆不覆蓋新通知、Admin 表單確認與重載、一般會員無入口、邀請只送所選 ID。原 7 項 Profile／調查／密碼重設與發布焦點瀏覽器回歸保留通過。

## 真實本機串接驗收

在 ChatGPT 內建瀏覽器操作真實 React → Python → MySQL：

- 測試用 Admin 精確查詢 `zoro`，確認原因後更正生日為 `2020-02-29`，重新載入再查仍保留；SQL 核對稽核操作者／目標／欄位名稱／原因，帳號仍為 ACTIVE。驗收後還原測試生日與暫時 Admin 權限，只改隔離資料庫。
- 瀏覽器停在通知中心時，另一個本機 API client 建立指定名單活動並以確認的 ID 邀請 `nami`；通知自動出現且有同意／拒絕控制，直接同意後完成報名，畫面顯示已核准。
- 一般會員 `sanji` 無 Admin 入口，直接進入頁面顯示沒有管理權限；真正 API 查詢回傳 403，轉傳邀請接受回傳 404。
- 探索頁預設不顯示已結束活動；選「已結束」後出現燈塔夕陽散步，並可選「發布時間：舊到新」。
- 最終 API 重啟、套用追加 migration 後健康檢查成功；連續 16 次未知信箱寄信申請即使各帶不同轉送 IP，前 15 次 200、第 16 次 429；沒有發出外部信件。已接受的真實邀請仍由專用通知端點回傳。

本機畫面：[Admin 更正後重載](../../output/playwright/week-two-admin-saved.png)、[通知邀請已同意](../../output/playwright/week-two-invitation-accepted.png)、[受邀後報名已核准](../../output/playwright/week-two-invitation-registered.png)。圖片保留於本機 ignored 輸出目錄，不隨 Git 提交。

## 驗收限制

小於 5 秒為自動化瀏覽器的普通通知及邀請控制到達斷言；真實 IAB 驗收確認自動到達與可操作，沒有宣稱量測其延遲或 Railway P95。千人負載、實體手機 QR、備份及正式部署未執行。大量歷史通知的輪詢成本列入 deferred-work，待負載量測後決定是否加入分頁／增量查詢。

本機 `run.ps1` 使用 `--no-proxy-headers`。經 Vite／反向代理連入時，共用的實際代理 IP 也共用來源配額；部署前需要明確驗證可信代理網路及標頭清洗策略。部署設定本次未變更，未聲稱 Railway 每訪客 IP 限流已驗證。一般登入／token 固定限流保留；本次新增滾動 gate 僅取代指定的房碼與寄信規則。

本機升級須先執行 `python -m app.cli migrate`，再重啟 API；新增表是運作前提。請依 backend README 的 Mailpit 測試設定，避免使用真實信件傳輸。
