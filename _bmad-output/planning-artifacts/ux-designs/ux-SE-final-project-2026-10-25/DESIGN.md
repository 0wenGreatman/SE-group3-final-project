---
name: 活動報名與社交揪團平台
description: 可點擊網頁操作原型的暫定視覺參考，尚未採納為品牌規範。
status: draft
created: 2026-10-25
updated: 2026-10-28
language: zh-TW
sources:
  - ../../prds/prd-SE-final-project-2026-10-24/prd.md
  - ../../srs-SE-final-project-2026-10-24/軟體需求分析文件-活動報名與社交揪團平台.md
colors:
  background: '#F6F7F8'
  surface: '#FFFFFF'
  ink: '#20272D'
  muted: '#59636B'
  border: '#D5DBE0'
  control-border: '#7B8790'
  primary: '#263D4A'
  on-primary: '#FFFFFF'
  soft: '#EDF2F4'
  error: '#9D2929'
  success: '#236246'
  focus: '#527F9D'
  selected: '#D4E2E9'
  heat-high: '#A8C4D2'
typography:
  title:
    fontFamily: 'system-ui, -apple-system, Segoe UI, Microsoft JhengHei, sans-serif'
    fontSize: 32px
    fontWeight: '700'
    lineHeight: '1.3'
  heading:
    fontFamily: 'system-ui, -apple-system, Segoe UI, Microsoft JhengHei, sans-serif'
    fontSize: 23px
    fontWeight: '700'
    lineHeight: '1.4'
  body:
    fontFamily: 'system-ui, -apple-system, Segoe UI, Microsoft JhengHei, sans-serif'
    fontSize: 16px
    fontWeight: '400'
    lineHeight: '1.6'
  meta:
    fontFamily: 'system-ui, -apple-system, Segoe UI, Microsoft JhengHei, sans-serif'
    fontSize: 14px
    fontWeight: '400'
    lineHeight: '1.6'
rounded:
  sm: 4px
  md: 6px
  lg: 10px
  xl: 12px
spacing:
  '1': 4px
  '2': 8px
  '3': 12px
  '4': 16px
  '5': 24px
  '6': 32px
  gutter: 24px
  margin-mobile: 16px
  margin-desktop: 28px
components:
  button-primary:
    background: '{colors.primary}'
    foreground: '{colors.on-primary}'
    radius: '{rounded.md}'
    minHeight: 44px
  event-card:
    background: '{colors.surface}'
    border: '{colors.border}'
    radius: '{rounded.lg}'
  form-field:
    background: '{colors.surface}'
    border: '{colors.control-border}'
    radius: '{rounded.md}'
  poll-grid:
    selectedBackground: '{colors.selected}'
    border: '{colors.border}'
---

# 視覺設計草案

## Brand & Style

**[ASSUMPTION]** 使用者尚未提供品牌、配色、字體或參考產品。本文件從可點擊原型的 [styles.css](mockups/styles.css) 萃取暫定樣式，目的是讓操作層級、名額與資格容易辨識，供試走後調整；不將它描述為使用者已選定的品牌風格。

產品名稱先沿用來源名稱，不新增企業帳號、品牌識別或行銷主張。原型採淺色中性底、清楚文字、細邊線與單一深色主要操作。行為詳見 [EXPERIENCE.md](EXPERIENCE.md)。原型可由 [index.html](mockups/index.html) 開啟，互動位於 [app.js](mockups/app.js) 與 [account-admin.js](mockups/account-admin.js)。v0.2帳號頁沿用表單元件，桌面左側表單、右側說明；Admin以管理分頁與表格呈現，仍為暫定版型。

## Colors

**[ASSUMPTION]** `{colors.background}` 為頁面底，`{colors.surface}` 為卡片與表單；`{colors.ink}` 為主文字，`{colors.muted}` 為補充資訊。`{colors.primary}` 與 `{colors.on-primary}` 配對主要按鈕，`{colors.soft}` 表示資訊分區。`{colors.border}` 用於分隔，必要輸入邊界使用較深的 `{colors.control-border}`。

`{colors.error}`、`{colors.success}` 搭配明確結果文字；不能僅用紅綠表示資格。`{colors.selected}` 加上選取框與可讀狀態表達時間格。`{colors.focus}` 為可見鍵盤焦點。正式實作目標為一般文字4.5:1、大字與必要非文字介面3:1，應按實際字級、背景與控制狀態量測；目前未宣稱全站對比或無障礙驗收通過。深色模式尚未定義。

## Typography

**[ASSUMPTION]** 系統字體優先，繁體中文可使用 Microsoft JhengHei，不載入外部字體。頁面標題 `{typography.title.fontSize}`、區塊標題 `{typography.heading.fontSize}`、內文 `{typography.body.fontSize}`、補充資料 `{typography.meta.fontSize}`。日期、截止與結果不可縮成難讀裝飾字；手機標題可縮至27px但保留完整語意。

## Layout & Spacing

**[ASSUMPTION]** 對齊原型：桌面主容器最大1180px，左右 `{spacing.margin-desktop}`；詳情為主要內容加320px操作摘要，間距 `{spacing.gutter}`。探索活動卡片三欄，1000px以下兩欄；詳情在1000px以下堆疊，620px以下表單與卡片單欄、側邊 `{spacing.margin-mobile}`。這些斷點為參考，不新增全站手機適配需求。

內容區塊通常採 `{spacing.5}` 內距，關聯控制間距 `{spacing.3}`；欄位說明靠近欄位，狀態與下一步靠近主要操作。手機簽到參考面板最大390px，在窄裝置縮至可用寬度。原型頂部獨立顯示「模擬資料」與角色／時間控制，不能與正式產品導航混同。

## Elevation & Depth

**[ASSUMPTION]** 主要以背景與細邊線分組，卡片不靠重陰影形成層級。對話框有遮罩；手機示意框與短暫訊息可有輕陰影。不得讓浮層遮住錯誤、焦點或主要按鈕；訊息關閉後重要結果仍可在頁面讀取。

## Shapes

**[ASSUMPTION]** 狀態標籤採 `{rounded.sm}`，輸入／按鈕 `{rounded.md}`，卡片／面板 `{rounded.lg}`，對話框 `{rounded.xl}`。圓形簽到圖示僅補充結果；不能取代「簽到完成」及時間文字。

## Components

v0.4延伸：個人資料採主欄表單與側欄權限說明；公開Profile只有文字縮寫頭像、暱稱、自介與縣市，不新增圖片上傳。公開／私人資料分卡，姓名與換信箱獨立提交。性別／生日用唯讀文字加Admin協助說明；Admin表單以勾選欄位避免覆寫未修改資料。忘記密碼沿用帳號卡，統一申請回應，無效提交保留重新申請入口。「模擬收件匣」以Prototype Tool標示，與產品表單區別；錯誤使用alert並移焦，成功使用status。視覺仍為UX草案。

下列名稱與 EXPERIENCE.md 一致；英文括號提供原型實作概念對照，不鎖定UI套件。

| 元件 | 暫定視覺規則 |
| --- | --- |
| 導航列 | 白底、細底線，目前頁用深色文字及底線；原型展示工具列獨立分區。 |
| 活動卡片（EventCard） | 白底、圓角10px、柔色標題區；日期地點清楚，類型與全部分類分行顯示。 |
| 篩選列（FilterBar） | 控制標籤置頂；選取分類有checkbox與文字；條件群組與排序可掃讀。 |
| 狀態標籤（StatusBadge） | 有框小標籤，文字完整；核准等狀態可用語意色但仍靠文字辨識。 |
| 表單欄位（FormField） | 白底、較深邊界、圓角6px，標籤與限制常駐；唯讀淺底且顯示鎖定原因。 |
| 主要按鈕（Button） | 深色填底、白字、至少44px高；次要按鈕白底有框，危險操作文字明確。 |
| 確認對話框（ConfirmDialog） | 圓角12px、明確標題與後果、取消及具體確認動作，背景遮罩。 |
| 回饋訊息（Notice） | 文字與左側語意線，成功／錯誤分明；重要結果保持可讀。 |
| 管理名單（DataTable） | 表頭淺底、列有分隔，操作欄靠相應對象；窄桌面以獨立捲動區容納。 |
| 時間格（PollGrid） | 日期表頭與時間表側，格至少48px高，已選底色加內框；不只靠熱度色。 |
| 統計熱度圖 | 保留時間格對齊，每格有總人數文字；參與名單分開，無姓名對格視覺提示。 |
| 通知項目（NotificationItem） | 事件文字、時間與來源；未讀以側線加未讀文字／狀態辨識。 |
| QR 簽到面板（CheckinResult） | 單欄、主結果大字、活動與時間可讀；原型「模擬掃碼」標籤常駐。 |
| 星等分享表單（ReviewComposer） | 星等五個明確選項，選取有框及文字語意，正文輸入與300字計數相鄰。 |
| 調查建立表單 | 以既有欄位排列日期／開始／結束與移除按鈕；目前日期數常駐，手機依可用寬度堆疊。 |
| 分享預覽 | 延續討論貼文外觀，確認與返回修改並列，預覽的遮罩與正式公開內容一致。 |
| 模擬情境工具 | 以資訊區塊分隔、明示「原型」，避免與產品操作混同；工具時鐘的目前時間顯示於頂部。 |

v0.3新增的調查統計色階沿用 `{colors.surface}`、`{colors.soft}`、`{colors.selected}`、`{colors.heat-high}`、`{colors.primary}`，分別表示0%、1～25%、26～50%、51～75%、76～100%；最高階搭配 `{colors.on-primary}` 文字。每格仍有數字與文字圖例。此為 **[ASSUMPTION]** 原型視覺，不表示品牌定案。

## Do's and Don'ts

| 採用 | 避免 |
| --- | --- |
| 待審、候補、核准、邀請與簽到各有文字標示 | 用同一「加入成功」畫面代表不同狀態 |
| 將開始、結束與各種截止分項顯示 | 一個模糊倒數取代所有期限 |
| 只在活動管理顯示授權的報名者個資 | 以真實姓名／Email補充公開卡片 |
| 以原型試走確認視覺與密度 | 將暫定tokens當作使用者已採納品牌 |
| 保留主辦統計與個人回覆的視覺隔離 | 姓名滑過時高亮對應時段 |

本輪沒有使用者視覺參考輸入或已確認品牌方向；下一版依試走意見收斂。本文件保持draft，不作正式功能或可用性驗收通過紀錄。
