# 修正：AT-02 撤邀後用通用標題確認本人的取消紀錄

分支：`test/at-02-revoked-history-locator`
基線：`0dde243`（main，已合併 PR #63）
相關：#57（撤邀後查不到取消紀錄）、#58（修正 #57）、`FR-029`、`FR-030`、`FR-038`

## 問題

AT-02「指定名單」案例在撤邀後，仍然用**原活動標題**到「我的報名」找取消紀錄：

```js
titledArticle(member, event.title).getByText("已取消", { exact: true })
```

#58 修正 #57 之後，畫面行為改成：

- 會員在「我的報名」看得到自己的取消紀錄（FR-038）；
- 但活動本身仍然看不到（FR-029、FR-030），所以這列的標題是通用的「受邀活動（邀請已撤銷）」，不顯示原活動名稱，也沒有連結。

測試還在找原活動標題，於是把正確的畫面誤判成失敗。這段用的是 `expect.soft`，所以測試會繼續跑完：私人房間案例通過，指定名單案例最後被標記為失敗。

## 確認

- 讀最新 main：測試仍然用 `titledArticle(member, event.title)` 找；`Explore.jsx` 撤邀後的報名列標題固定是「受邀活動（邀請已撤銷）」。
- 在本機瀏覽器用同樣的找法檢查一筆已撤邀的報名：
  - API 有回傳 `CANCELLED / INVITATION_REVOKED`；
  - 以原活動標題找報名列，找到 0 筆，頁面上也沒有原標題；
  - 以通用標題找，找到 1 筆，顯示「已取消」，沒有連結。
- 用修改前的測試跑 AT-02：私人房間通過，指定名單在「本人重新載入我的報名後仍可看見已取消紀錄」這一行失敗，跟組員的回報一致。

## 修正

只改測試，不改網頁。`tests/frontend/acceptance/at-02.spec.js` 撤邀步驟的「我的報名」檢查改成：

- 用通用標題「受邀活動（邀請已撤銷）」找到這筆紀錄，而且只有 1 筆；
- 這筆紀錄顯示「已取消」與「主辦已撤銷邀請」，裡面沒有任何連結；
- 整個頁面都沒有原活動標題、介紹、地點，也沒有指向這場活動的連結；
- 改成一般斷言（不再用 `expect.soft`），失敗時立刻停下來，方便看出問題。

保留不變：

- 撤邀後本人 API 仍回傳這筆 `CANCELLED / INVITATION_REVOKED` 報名的斷言；
- 活動頁與邀請連結都顯示「找不到這場活動」、再報名回 404 等既有檢查。

## 驗證

用 `tests/run_local.py --acceptance AT-02` 在隔離環境（獨立的 MySQL、Mailpit 與後端）執行：

- 修改前：`1 failed, 1 passed`，失敗在上述那一行；
- 修改後：`2 passed`，私人房間與指定名單兩個案例都通過。報告：`output/documents/JoinPal-AT-02-local-20261208-202114-903668.md`（已包含下方複查修正）。

## 複查修正

組員複查 `b2d1a05` 時指出：活動介紹與地點用 `getByText(..., { exact: true })` 檢查，只會抓到**單獨顯示**的原值。如果畫面改成「區域・地點」或「活動介紹：內容」這種帶前綴的寫法，原值其實洩漏了，但完全比對仍找到 0 筆，斷言照樣通過。

修正：拿掉這兩處的 `{ exact: true }`，改用子字串比對，跟原活動標題的檢查一致，仍然要求 `toHaveCount(0)`。介紹與地點都帶有每次執行獨有的 `suffix`，所以子字串比對不會誤中其他文字。修正後重跑 AT-02，兩個案例仍然通過。

## 執行注意事項

- 第一次在本機跑 Playwright 前，要在 `code/frontend` 執行 `npm install` 與 `npx playwright install chromium`。
- 驗收測試要用後端的 Python 執行：`code/backend/.venv/bin/python tests/run_local.py --acceptance AT-02`。
