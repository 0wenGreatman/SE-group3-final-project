**[系統 Demo 影片（YouTube）](https://www.youtube.com/watch?v=UdpdOSkdh8w)**

# JoinPal｜活動報名與社交揪團平台

中央大學資訊管理所 115 學年度軟體工程第 3 組期末專案。JoinPal 整合活動探索、公開／私人房間／邀請制活動、報名審核與候補、共同主辦、時間調查、通知、簽到及分享討論等流程。

- [正式網站（Google Cloud Run）](https://joinpal-public-wsi3qkhqva-de.a.run.app/)
- [GitHub Actions 執行與發布紀錄](https://github.com/0wenGreatman/SE-group3-final-project/actions)

## 系統架構

React + JavaScript + Vite 前端經由 `/api` 呼叫 FastAPI 後端；後端透過 SQLAlchemy Core / PyMySQL 操作 MySQL，並使用交易處理資料一致性。前端本機由 Vite 將 `/api` 代理至後端；正式環境由 Cloud Run 容器同源提供前端靜態檔與 API，使用 Cloud SQL、Secret Manager 和 Gmail API。本機寄信採 Mailpit，避免實際對外寄信。

## 專案目錄

| 路徑 | 說明 |
| --- | --- |
| [`code/frontend/`](code/frontend/) | React 前端、頁面、UI 元件、API adapter 與 Vite 設定；[前端說明](code/frontend/README.md) |
| [`code/backend/`](code/backend/) | FastAPI API、業務流程、Repository、設定與本機啟動腳本；[後端說明](code/backend/README.md) |
| [`code/database/`](code/database/) | MySQL 資料庫建表腳本與相關文件 |
| [`tests/`](tests/) | 前後端單元／整合、Playwright、資料庫、冒煙及效能／壓力驗收；[測試說明](tests/README.md) |
| [`deploy/app/`](deploy/app/) | 共同應用程式部署封裝與 Docker 建置；含早期 Railway 歷史說明 |
| [`deploy/gcp/`](deploy/gcp/) | Google Cloud Run／Cloud SQL 部署及隔離驗收腳本；[GCP 部署說明](deploy/gcp/README.md) |
| [`.github/workflows/`](.github/workflows/) | GitHub Actions 測試、Cloud Run 自動部署及 GitHub Pages 介面原型發布 |
| [`mid-docs/`](mid-docs/) | 課程繳交文件（包含文件 G：AI 應用文件） |
| [`_bmad-output/`](_bmad-output/) | 需求、設計與實作過程的規格及驗證產物 |
| [`output/documents/`](output/documents/) | 測試計畫、驗收報告與執行證據索引 |

### 依賴及環境設定

| 檔案 | 用途 |
| --- | --- |
| [`code/frontend/package.json`](code/frontend/package.json) | npm 套件、開發／建置／測試指令 |
| [`code/frontend/package-lock.json`](code/frontend/package-lock.json) | npm 鎖定版本，使用 `npm ci` 重現安裝 |
| [`code/backend/requirements.txt`](code/backend/requirements.txt) | Python 直接依賴及版本範圍 |
| [`code/backend/requirements.lock.txt`](code/backend/requirements.lock.txt) | Python 鎖定版本，本機 setup 與 CI 使用 |
| [`code/backend/.env.example`](code/backend/.env.example) | 本機開發環境變數範例，首次 setup 產生 `.env` 並替換本機密碼 |
| [`code/backend/compose.yaml`](code/backend/compose.yaml) | 本機 MySQL 與 Mailpit 容器 |
| [`code/database/schema.sql`](code/database/schema.sql) | MySQL 初始資料庫結構 |

## 本機開發（Windows / PowerShell）

需要 Git、Python 3.11 以上、Node.js 22（建議 22.12 以上）、npm、Docker Desktop（含 Docker Compose）。先取得 repo 並進入根目錄，啟動 Docker Desktop。

**終端機一：後端**

```powershell
cd code/backend
.\setup.ps1
.\run.ps1
```

首次 setup 建立 Python 虛擬環境、產生本機 `.env`、安裝鎖定依賴、啟動容器、執行增量遷移與開發 seed。後續啟動通常只需 `.\run.ps1`。

**終端機二：前端**（從 repo 根目錄開始）

```powershell
cd code/frontend
npm ci
npm run dev
```

| 服務 | 本機位址 |
| --- | --- |
| JoinPal 網頁 | http://127.0.0.1:5173/ |
| FastAPI API 文件 | http://127.0.0.1:8000/docs |
| API／MySQL 健康檢查 | http://127.0.0.1:8000/api/health |
| Mailpit 收信介面 | http://127.0.0.1:8025/ |
| MySQL | `127.0.0.1:3307` |

前端不需資料庫密碼或 `.env`。停止前後端可按 `Ctrl+C`；如不再使用本機資料服務，可在 `code/backend` 執行 `docker compose stop`（保留 MySQL volume）。

**注意：** `.env.example` 只供本機範例，勿提交實際 `.env`、OAuth 憑證、資料庫密碼或部署密鑰。`code/database/schema.sql` 含破壞性 DROP 語句，不可直接對已有資料的環境執行；既有資料庫由應用程式增量遷移，正式環境不執行開發 seed。

## 測試與建置

先安裝上述依賴、啟動 Docker Desktop；以下在 `code/frontend` 執行前端單元測試、正式建置與瀏覽器依賴安裝：

```powershell
npm test
npm run build
npx.cmd playwright install chromium
```

回到 repo 根目錄，執行集中式測試入口：

```powershell
.\code\backend\.venv\Scripts\python.exe tests\run_local.py
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --browser-only
.\code\backend\.venv\Scripts\python.exe tests\run_local.py --acceptance AT-01
```

第一個指令整合前端單元、build、後端隔離／整合、資料庫 schema 測試；`--browser-only` 使用模擬 API 的 Chromium 回歸，`--acceptance AT-01` 使用真實 HTTP、FastAPI、MySQL 與 Mailpit 進行瀏覽器驗收。兩類結果不同，不能互相取代。`run_local.py` 會建立隔離的 Compose 測試環境；自動產生的報告與執行紀錄見 `output/documents/`、`output/test-runs/<run_id>/`。完整案例、雲端驗收、效能與壓力測試參見 [tests/README.md](tests/README.md) 與 [軟體測試計畫](output/documents/JoinPal-TEST-PLAN.md)。

## CI/CD 與正式部署

- [`cloud-run.yml`](.github/workflows/cloud-run.yml)：PR 及推送 `main` 會執行後端 MySQL／Mailpit 測試、前端單元測試與 build。只有測試通過、推送到 `main` 且仍是最新提交才會發布正式 Cloud Run 服務。
- [`deploy/app/package.mjs`](deploy/app/package.mjs)：依白名單封裝應用程式建置上下文；CI 以 Docker 建置並推送 Artifact Registry，再使用映像 digest 部署 Cloud Run（`asia-east1`），切換流量至修訂版並確認 `/api/health` 的 MySQL 檢查。發布權限透過 Workload Identity Federation，正式憑證與資料庫連線設定由 Secret Manager 管理。
- [`deploy.yml`](.github/workflows/deploy.yml)：獨立發布 GitHub Pages 介面原型，不等同正式應用程式部署。

正式部署操作見 [GCP 部署文件](deploy/gcp/README.md)。早期 Railway 部署僅為歷史記錄，不能當作現行發布方式。請透過 Actions 的部署工作及目前 Cloud Run 修訂版、流量和健康端點確認最新部署狀態；通過 PR 測試不代表新修訂版已上線。
