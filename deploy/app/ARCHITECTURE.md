# JoinPal 第一週系統架構

更新：2026-11-02。此圖描述目前實際部署，供第一週 C 項交付與課堂簡報使用。

```mermaid
flowchart TB
  Visitor[訪客／參與者／主辦人]
  subgraph Client[使用者瀏覽器]
    React[React + JavaScript\n探索、帳號、活動、報名、通知]
  end
  subgraph Railway[Railway · JoinPal · production]
    Edge[HTTPS 公開入口]
    subgraph Web[joinpal-public · Docker · port 8080]
      Static[React 靜態檔案與政策頁]
      API[Python FastAPI\n同源 /api]
      Domain[欄位驗證／權限／報名與審核規則]
      Worker[Python 背景寄信工作\n每 5 秒處理 outbox]
    end
    MySQL[(MySQL 8.4\n私人網路)]
    Volume[(持久化 Volume\n/var/lib/mysql)]
  end
  Gmail[Google Gmail API\n僅 gmail.send 授權]
  Inbox[使用者電子信箱]
  Visitor --> React
  React -->|HTTPS／HttpOnly Session Cookie| Edge
  Edge --> Static
  Edge --> API
  Static -->|HTML、JS、CSS| React
  API --> Domain
  Domain -->|SQLAlchemy + PyMySQL\n交易與活動列鎖| MySQL
  MySQL --- Volume
  Worker -->|讀取待寄信件／記錄結果| MySQL
  Worker -->|HTTPS／後端私密憑證| Gmail
  Gmail --> Inbox
  Inbox -->|30 分鐘一次性驗證／重設連結| React
```

## 邊界與資料

- 正式網址：<https://joinpal-public-production.up.railway.app/>。
- 同一個 FastAPI 服務提供 React 建置檔與 API，不需要跨網域登入。
- MySQL 無公開連線入口；既有 28 張業務表包含帳號、主辦權、活動及
  私人房間結構，另有 Session、限流、寄信佇列、migration 四張技術表。
- 建立／報名 API 開放 Public 與 Private Room 活動；Invitation-only 尚未開放。
  線上服務需重新部署才會包含私人房間。完整第一週 FR 差距見 [驗收紀錄](WEEK-ONE-ACCEPTANCE.md)。
- 密碼用 Argon2 雜湊；Session 與驗證 token 僅保存雜湊。
  outbox 在成功寄送後清除內文。正式環境關閉開發帳號入口與 Mailpit 連結。
- 註冊先寫入帳號及待寄信件；驗證成功才允許會員受限操作。
  Auto 核准與 Manual 審核均由後端交易決定狀態及名額。

## 建置與發布

```mermaid
flowchart LR
  Source[本機 React／Python／schema 原始碼] --> Package[允許清單打包\ndeploy/app/package.mjs]
  Package --> CLI[Railway CLI 上傳]
  CLI --> Build[Node 建置 React\nPython 執行映像]
  Build --> Start[等待 MySQL\n非破壞式 migration]
  Start --> Health[GET /api/health 通過]
  Health --> Live[切換公開服務]
  Secrets[Railway 環境變數] --> Start
```

GitHub 保存程式碼與文件；目前 Railway 使用 CLI 部署，尚未連接
GitHub 自動部署。因此 push GitHub 不會自動更新線上服務。私密憑證與
本機資料庫不進入 Git 或原始碼部署包。

本機開發使用 Vite `5173` 將 `/api` 代理至 FastAPI `8000`，MySQL
為 Docker `3307`。測試信件使用 Mailpit；正式服務使用 Gmail API。

目前為 Free 方案、單副本與單一 MySQL，尚未配置自動備份及高可用。
部署操作、變數及復原方式見 [README](README.md)。
