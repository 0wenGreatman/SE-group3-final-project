# JoinPal 測試覆蓋率報告

- 依據 [JoinPal 測試計畫 v1.5 §10](JoinPal-TEST-PLAN.md#10-測試覆蓋率coverage)
- 執行識別碼 `coverage-20261214-184039`，時間 2026-12-14 18:40 至 19:24（Asia/Taipei），Git `d22aced9521b41b8072698e7da0863c7a2f1a125`。[工具版本與計畫 SHA-256](../test-runs/coverage-20261214-184039/environment.json)
- 本機 Windows，Node.js 24.14.0、Python 3.11.9、Playwright 1.65.0、Chromium Headless Shell 158.0.8127.18、Docker 29.5.3、Docker Compose 5.1.4。
- 應用程式量測使用 c8 12.0.0、pytest-cov 7.1.0、Coverage.py 7.18.0、Vite 8.3.5、vite-plugin-istanbul 9.0.1。整合及驗收使用本輪專用的 MySQL 8.4、Mailpit v1.27、虛構資料及 loopback 連線。IT-12 的獨立 schema 測試沿用測試程式固定的 `mysql:26.10.0` 映像。

## 套件與程式碼覆蓋率

| 套件 | 測試結果 | 行覆蓋率 | 分支覆蓋率 | 目標與證據 |
| --- | --- | ---: | ---: | --- |
| 前端單元 | 73 通過 | 90.32%（588／651） | 92.64%（277／299） | 行 ≥80%、分支 ≥70%，達標。[測試紀錄](../test-runs/coverage-20261214-184039/coverage/frontend/runner.log) · [HTML](../test-runs/coverage-20261214-184039/coverage/frontend/index.html) · [JSON](../test-runs/coverage-20261214-184039/coverage/frontend/coverage-final.json) |
| 後端隔離與 MySQL／Mailpit 整合 | 隔離 56、整合 363 通過 | 96.78%（3,543／3,661） | 90.03%（587／652） | 行 ≥85%、分支 ≥75%，達標。[runner 報告](JoinPal-LOCAL-INTEGRATION-local-20261214-184122-f04805.md) · [HTML](../test-runs/coverage-20261214-184039/coverage/backend/html/index.html) · [JSON](../test-runs/coverage-20261214-184039/coverage/backend/coverage.json) |
| 前端 Chromium 模擬 API 回歸 | 83 通過 | 70.30%（1,120／1,593） | 63.86%（1,382／2,164） | 首輪基線。[測試紀錄](../test-runs/coverage-20261214-184039/coverage/browser-regression-verified/runner.log) · [Playwright JSON](../test-runs/coverage-20261214-184039/coverage/browser-regression-verified/playwright-results.json) · [HTML](../test-runs/coverage-20261214-184039/coverage/browser-regression-verified/index.html) · [覆蓋率 JSON](../test-runs/coverage-20261214-184039/coverage/browser-regression-verified/coverage-final.json) |
| 前端 Chromium 真實堆疊驗收 | AT-01～AT-10 共 29 通過 | 83.30%（1,327／1,593） | 75.46%（1,633／2,164） | 首輪基線，彙整 220 份文件。[案例紀錄](../test-runs/coverage-20261214-184039/coverage/browser-acceptance-verified/cases.json) · [HTML](../test-runs/coverage-20261214-184039/coverage/browser-acceptance-verified/index.html) · [JSON](../test-runs/coverage-20261214-184039/coverage/browser-acceptance-verified/coverage-final.json) |

## 範圍與定位檢查

- 前端單元涵蓋 `domain.js`、`notification-state.js`、`poll-grid.js`、`repository.js` 共四檔。排除舊原型 `mock-repository.js`、`seed.js`，兩者既有測試仍執行。瀏覽器 Hook `useRequestScope.js` 納入瀏覽器分母。c8 與計畫中的 Node 預跑行覆蓋率同為 90.32%，分支值相差 −0.29 個百分點。工具計數口徑不同，正式 c8 比較以本輪為起點。
- 後端 Coverage.py 以 `code/backend/app/` 內 37 個 Python 檔的可執行 statements 和工具辨識的 branch arcs 為分母。後端隔離與 MySQL／Mailpit 的 pytest 同一輪累計。獨立 schema 測試記錄於 runner，另外保留其測試結果。
- 本機一般前端 build 通過，獨立 schema 測試 5／5 通過。後端整合有一則 Starlette TestClient 與 httpx 的棄用警告。瀏覽器量測完成後已重新建置一般前端 bundle。[schema 紀錄](../test-runs/local-20261214-184122-f04805/07.log) · [後端整合紀錄](../test-runs/local-20261214-184122-f04805/09.log) · [一般建置紀錄](../test-runs/coverage-20261214-184039/normal-build-restored.log)
- Chromium 回歸及真實堆疊共用覆蓋率模式建置，各自蒐集每份文件的 `window.__coverage__`。HTML 和 JSON 經 source map 對回 `src/**/*.jsx` 與 `src/useRequestScope.js` 的 16 個原始檔。測試資料、依賴、產出 bundle、CSS 和素材不計入分母。
- 首份瀏覽器文件的報告在 `src/pages/Profile.jsx:18` 將 `errors[name] ? "invalid" : ""` 對回原始 JSX，兩個分支計數為 0 與 84。原始計數檔及映射報告隨本輪保留。[定位樣本](../test-runs/coverage-20261214-184039/browser-map-sample/report/index.html)
- 首次模擬回歸 83 項通過。檢查發現 Chromium 導覽時可能中斷快照傳送，已修正並用含兩次重載的收藏案例確認收到三份文件。完整重跑紀錄了 93 份文件，首次測試與量測亦保留。[首次 Playwright 結果](../test-runs/coverage-20261214-184039/coverage/browser-regression/playwright-results.json) · [三份文件驗證](../test-runs/coverage-20261214-184039/browser-reload-probe/runner.log) · [建置 source map 檢查值](../test-runs/coverage-20261214-184039/coverage/browser-build-sourcemaps/sha256.json)

## 覆蓋缺口

| 計畫優先序 | 案例與證據缺口 |
| --- | --- |
| P0 | UT-09、IT-05／06／13／14。既有報名、候補優先和交易回滾測試已重跑。後端 `app/registrations.py` 分支 56／64，仍有候補選擇、順位及到期結算相關分支未命中。以整合紀錄逐項核對 P0 的恰到期及寫入失敗條件。[後端逐檔資訊](../test-runs/coverage-20261214-184039/coverage/backend/html/index.html) |
| P0 | IT-01／GAP-04。既有測試驗證重設、通知和舊 session 撤銷。此輪既有套件未對成功重設的帳號、時間及結果執行稽核對帳。重設服務中的成功交易目前可見密碼、憑證、session 和郵件寫入，尚待專案對帳確認。[重設服務](../../code/backend/app/services/accounts.py#L119) |
| P1 | UT-07。HTTP adapter 單元套件已覆蓋編碼、同源、逾時、403／409／422、非 JSON 及斷線。 `repository.js` 只有 5／76 個函式被單元測試呼叫，常用端點的成功結果與欄位映射仍是明確缺口。[前端逐檔資訊](../test-runs/coverage-20261214-184039/coverage/frontend/repository.js.html) |
| P1 | AT-01／02／03／06。模擬回歸分支較多未命中的頁面為 `Hosting.jsx`、`Explore.jsx`、`Polls.jsx`，分支覆蓋率分別為 51.65%、43.48%、46.96%。[瀏覽器逐檔資訊](../test-runs/coverage-20261214-184039/coverage/browser-regression-verified/index.html) |

## 驗收重跑與存檔

公開活動案例在共同主辦名單等待「人工簽到」按鈕逾時，另外兩個受限活動案例通過。Trace 顯示共同主辦人的 `/api/state` 在重載後仍回 HTTP 200，但活動版本為 1，並使用原本五天後的開始時間。測試 fixture 直接調整 MySQL 時程時未遞增版本，公開活動快照快取以版本辨認變更。已讓 fixture 的開窗及結束操作遞增版本，複驗沿用原本的使用者操作和斷言。[首跑案例報告及 trace](JoinPal-AT-04-local-20261214-190226-b85794.md) · [簽到測試 fixture](../../tests/frontend/acceptance/check_in_fixture.py) · [快照快取版本條件](../../code/backend/app/repositories/snapshot.py)

AT-04 在新的隔離資料庫複驗，三個子案例均通過。AT-09 的四個子案例也通過，Windows 暫時鎖定 trace 檔造成整輪在 AT-09 後中止。解除鎖定後已驗證並保存四份去敏 trace，AT-10 使用新的隔離資料庫補跑。[AT-04 複驗報告](JoinPal-AT-04-local-20261214-191639-042262.md) · [AT-09 報告](JoinPal-AT-09-local-20261214-191520-580baa.md)

真實堆疊的驗收彙整採各案例已通過的紀錄，AT-04 使用複驗，AT-10 使用補跑。首次套件結果、個別複驗結果和原始快照均有保存。[首次案例紀錄](../test-runs/coverage-20261214-184039/coverage/browser-acceptance/results.json) · [完整案例與快照來源](../test-runs/coverage-20261214-184039/coverage/browser-acceptance-verified/cases.json)

| 案例 | 通過數 | 報告 |
| --- | ---: | --- |
| AT-01 公開招募與報名 | 1 | [執行報告](JoinPal-AT-01-local-20261214-185705-9d523a.md) |
| AT-02 受限活動存取 | 2 | [執行報告](JoinPal-AT-02-local-20261214-185901-7ed66c.md) |
| AT-03 時間調查轉草稿 | 1 | [執行報告](JoinPal-AT-03-local-20261214-190124-20872f.md) |
| AT-04 簽到與活動後分享 | 3 | [複驗報告](JoinPal-AT-04-local-20261214-191639-042262.md) |
| AT-05 帳號驗證與重設 | 2 | [執行報告](JoinPal-AT-05-local-20261214-190448-1a2f88.md) |
| AT-06 取消、遞補與活動管理 | 4 | [執行報告](JoinPal-AT-06-local-20261214-190605-743d44.md) |
| AT-07 收藏、公告與通知 | 3 | [執行報告](JoinPal-AT-07-local-20261214-190946-e60f43.md) |
| AT-08 檢舉、行政處置與稽核 | 5 | [執行報告](JoinPal-AT-08-local-20261214-191120-700013.md) |
| AT-09 停復權與主辦權移轉 | 4 | [執行報告](JoinPal-AT-09-local-20261214-191520-580baa.md) |
| AT-10 獨立復開與活動期限 | 4 | [補跑報告](JoinPal-AT-10-local-20261214-191922-0e9dfa.md) |

## 核心流程與 Must 追溯

本輪以 A 文件的四條核心流程，加上 B 文件明列 Must 的 UC-02、UC-05、FR-079 為七個核對項目。UC-02 和 UC-05 各有獨立的業務准駁與一致性判準。核心流程的完整驗收另依規劃納入 SYS-02。未有本輪證據的必要子案例仍留在分母，完整取證率為 1／7（14.29%），目標為 100%。[專案管理規劃 A](../../mid-docs/A-軟體專案管理規劃文件-軟工期中-G3.docx) · [需求分析 B](../../mid-docs/B-軟體需求分析文件-軟工期中-G3.docx)

| 需求 | 本輪可用自動化證據 | 完整驗收還需核對 |
| --- | --- | --- |
| A 公開招募與報名 | AT-01 與 IT-04、IT-05 的既有整合斷言 | `NOT_RUN`，SYS-02 桌面指定環境連續三次 |
| B 受限活動存取 | AT-02 與 IT-02、IT-03 的既有整合斷言 | `NOT_RUN`，SYS-02 桌面指定環境連續三次 |
| C 時間調查轉草稿 | AT-03 與 UT-02、IT-07 的既有斷言 | `NOT_RUN`，SYS-02 桌面指定環境連續三次 |
| D 簽到與分享 | AT-04 複驗與 IT-08、IT-09 的既有整合斷言 | `NOT_RUN`，SYS-02 桌面與實機掃碼驗收 |
| UC-02 報名與候補 | AT-01／06 與 UT-09、IT-05／06／14 的既有報名與寫入故障斷言 | 尚需逐項確認恰到期、較早候補與新申請競合。本輪 ST-01／02／04 為 `NOT_RUN` |
| UC-05 簽到 | AT-04 複驗與 IT-08／14 的既有簽到時窗、並送及稽核回滾斷言 | 本輪 SYS-02 實機和 ST-03 為 `NOT_RUN`，尚缺回應遺失的完整追溯 |
| FR-079 獨立復開 | IT-11 既有獨立復開、移轉、到期結算與拒絕斷言，AT-09／10 共 8 項通過 | `PASS`，可獨立復開，原截止與到期結算保留，失格與原結束邊界均拒絕 |

## 重跑依據

1. 前端依賴由 `code/frontend/package-lock.json` 鎖定。於 `code/frontend` 使用 `npm.cmd ci`。本輪前端單元由 c8 執行 `node --test ../../tests/frontend/*.test.js`，啟用 `--all --src src --include 'src/**/*.js'` 及上述三項排除，輸出 text、json、html 和 raw V8 資料。
2. 後端在 `code/backend/.venv` 安裝 `pytest-cov==7.1.0` 和 `coverage==7.18.0`。設定 `COVERAGE_FILE` 至本輪新檔，設定 `PYTEST_ADDOPTS='--cov=./app --cov-branch --cov-append --cov-report='` 後執行 `python tests/run_local.py`。在 `code/backend` 執行 `python -m coverage json`、`python -m coverage html`、`python -m coverage report -m`。
3. 於 `code/frontend` 建置 `npm.cmd run build -- --mode coverage`，以 `JOINPAL_BROWSER_COVERAGE` 指定新快照目錄。回歸以 `npm.cmd run test:browser` 執行。真實堆疊沿用本機 runner 為 AT-01～AT-10 各建立獨立 Compose 環境，FastAPI 使用 loopback 埠 15185。兩套快照各用 `node code/frontend/scripts/browser-coverage.mjs <raw> <report>` 彙整。[驗收本輪入口](../test-runs/coverage-20261214-184039/run-acceptance.py) · [驗收快照彙整](../test-runs/coverage-20261214-184039/assemble-acceptance.py)
