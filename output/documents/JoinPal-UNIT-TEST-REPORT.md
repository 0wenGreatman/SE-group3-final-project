# JoinPal 單元測試報告

**結果 `PASS`。** 前端 32 項、後端 56 項，共 88 項通過，0 項失敗、0 項跳過。後端計數含 2 項使用記憶體 SQLite 的郵件佇列測試。此結果適用於測試計畫 `UT-01～04` 的既有案例。 [JoinPal 測試計畫 v1.2](JoinPal-TEST-PLAN.md#3-unit-testing-單元測試)

## 執行資訊

| 項目 | 紀錄 |
| --- | --- |
| `run_id` | `joinpal-unit-20261204-001807` |
| 程式版本 | `doc-owen` · `9792ab9389994fcd9964eaf4a02fcf511e0d8ca2` |
| 環境 | 本機 Windows，OS build `26200`。前端 Node.js `24.14.0`、npm `11.9.0`。後端 Python `3.11.9`、pytest `9.2.0`。 |
| 測試資料 | 使用各測試檔的案例資料、舊 mock repository、HTTP 或郵件替身。後端 Outbox 測試另用記憶體 SQLite。 |
| 執行時間 | `2026-12-04 00:18:07～00:18:11`（Asia/Taipei）。前端 `00:18:07～00:18:09`，後端 `00:18:08～00:18:11`。 |
| 通過條件 | 兩個測試程序皆以 `0` 結束，且各自收集到的案例全數通過。 |

## 結果與覆蓋

| 計畫案例 | 測試檔 | 通過／執行 | 狀態 | 主要驗證 |
| --- | --- | ---: | --- | --- |
| UT-01 | [flow-a.test.js](../../tests/frontend/flow-a.test.js) | 26／26 | `PASS` | 年齡與 Unicode 密碼、台北時間、活動發布、探索篩選、報名與候補、取消、簽到時窗、評價，以及舊 mock repository 回歸。 |
| UT-02 | [poll-grid.test.js](../../tests/frontend/poll-grid.test.js) | 3／3 | `PASS` | 半小時格點、跨午夜與時區、拖曳塗選，以及同日連續時段轉草稿。 |
| UT-03 | [notification-state.test.js](../../tests/frontend/notification-state.test.js) | 3／3 | `PASS` | 已讀失敗回滾、單筆與全部已讀重疊，以及跨身分或過期工作階段的遲到回應隔離。 |
| UT-04 | [test_client_ip.py](../../tests/backend/test_client_ip.py) | 35／35 | `PASS` | 來源 IP 解析、不同部署來源的設定驗證，以及無效來源資料的拒絕。 |
| UT-04 | [test_gmail.py](../../tests/backend/test_gmail.py) | 21／21 | `PASS` | Gmail 請求與 MIME、錯誤去敏、設定與 OAuth 流程，以及 SQLite Outbox 失敗重試、清除正文與重試上限。 |
| **合計** | | **88／88** | **`PASS`** | **0 失敗、0 跳過** |

後端以 pytest 展開參數後的執行數計算。`UT-05～10` 的完整案例組本次為 `NOT_RUN`，其中部分規則已有 `UT-01～04` 的斷言可沿用。真 MySQL／Mailpit 整合測試與真實堆疊瀏覽器驗收本次亦為 `NOT_RUN`。 [測試計畫的待補案例與整合範圍](JoinPal-TEST-PLAN.md#待補強或確認的案例)

## 重現方式

前端在 `code/frontend` 執行。首次設定以 `npm.cmd ci` 安裝 [鎖定依賴](../../code/frontend/package-lock.json)。先前 `flow-a.test.js` 因 `validator` 未安裝而無法載入，補齊依賴後，本次 26 項均通過。

```powershell
npm.cmd test
```

後端在 `code/backend` 執行。本次使用 `code/backend/.venv` 的 Python 3.11，並依 [requirements.lock.txt](../../code/backend/requirements.lock.txt) 安裝套件。以下保留執行當時的檔案路徑。測試移至 repo 根目錄後的指令見 [tests/README.md](../../tests/README.md#逐套執行)。

```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/test_client_ip.py tests/test_gmail.py
```

### 測試程序摘要

```text
Node.js    tests 32, pass 32, fail 0, skipped 0, duration_ms 349.6518
pytest     collected 56 items, 56 passed in 1.73s
```

## 建議下一步

1. **先取得本機整合基線。** 執行前端 build 與獨立 schema 測試，再用測試專用 MySQL 8.4（`127.0.0.1:3307`）和 Mailpit（SMTP `1025`、UI `8025`）跑後端全套 `pytest -q`。先確認目標是專用環境，由 fixture 建立並清理 `joinpal_test_<uuid>`。這一輪交付各案例的執行結果，讓團隊知道哪些既有斷言可直接沿用。 [測試環境與指令](JoinPal-TEST-PLAN.md#環境與既有執行入口)
2. **優先補規格差異的斷言。** 先驗名額分配前結算到期保留與候補優先（`IT-05`，重構後加 `IT-14`）、成功重設密碼的去敏稽核（`IT-01`），以及主辦權移轉與獨立復開（`IT-11`）。逐項記錄 API 結果與提交後資料，再依重構介面補 `UT-09～10`。 [已知落差與判定依據](JoinPal-TEST-PLAN.md#基線已知落差與修正後的驗收)
3. **用 AT-01 建立第一條真實堆疊驗收。** 以 Playwright 連到真 FastAPI／MySQL，讓主辦與會員各用獨立瀏覽器工作階段，完成公開活動發布、報名、候補和人工審核，重載後核對狀態與通知。保留去敏 trace 或資料對帳，供後續 `AT-02～05` 沿用。 [真實堆疊驗收案例](JoinPal-TEST-PLAN.md#真實堆疊驗收案例)
