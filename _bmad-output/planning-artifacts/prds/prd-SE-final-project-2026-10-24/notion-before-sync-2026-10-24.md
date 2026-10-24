> <b>需求編號權威清單 V5.2｜2026-10-24</b>。本頁取代原 V4／V4.1 的規格敘述；FR 原編號 001～068 永久保留，新增編號 069～077。全部 FR 屬本期 Must；設計假設以「待驗證」標示，不代表已實作。舊版規劃已整合，不再以本文之外的歷史段落作為執行依據。

<table-of-contents />

## 一、產品定位與範圍

本系統為響應式 Web 活動報名及社交揪團平台，參考 ACCUPASS 的活動報名方式，任何有效會員均可發起公開活動、私人房間或指定名單活動；同一使用者可在不同活動扮演主辦人、共同主辦人及參與者。本期功能包含九大原模組及新增跨模組流程，共 <b>77 項 FR、14 項 NFR 及以下正式 BR</b>。

<b>本期排除：</b> 支付、退款、分帳、電子收據、自訂報名表、服務學習時數、平台統計儀表板、複雜推薦與評論下留言；不做原生 App。免費活動為範圍。

<b>來源與版本：</b> 依本頁原 V4.1 FR／BR／NFR 與後續逐項使用者決策整合。核心規則可作為 SRS 建模基準；未量化 NFR 及部分資料欄位仍是設計假設。

## 二、角色及權限

<table fit-page-width="true" header-row="true">
<tr>
<td>
角色
</td>
<td>
定義
</td>
<td>
關鍵權限與限制
</td>
</tr>
<tr>
<td>
Guest
</td>
<td>
未登入訪客
</td>
<td>
只能查看 Public 活動與公開討論板
</td>
</tr>
<tr>
<td>
User／Participant
</td>
<td>
有效會員、某活動的參與者
</td>
<td>
建立活動、申請報名、收藏、取消、投票、簽到及評論；不得自報自己管理的活動
</td>
</tr>
<tr>
<td>
Owner（現任）
</td>
<td>
一場活動唯一現任主辦人
</td>
<td>
具有共同主辦管理、主動截止、活動治理權；與 created\_by 原始建立者分開
</td>
</tr>
<tr>
<td>
Co-organizer
</td>
<td>
某活動授權共同主辦
</td>
<td>
編輯允許欄位、審核、人工候補、公告、簽到；不能操作 Owner 專屬任命／提前截止
</td>
</tr>
<tr>
<td>
Admin
</td>
<td>
平台管理員
</td>
<td>
停權／恢復、指派接任 Owner、下架及檢舉治理；等待任命期間既有 Co-organizer 操作不中斷
</td>
</tr>
</table>

## 三、各功能模組與需求編號權威清單

每筆 FR 的「驗收依據」表示預期行為，不表示完成實作。原 FR-001～FR-068 保持編號，新增 FR-069～FR-077。

### M01 帳號與角色

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-001
</td>
<td>
註冊與登入
</td>
<td>
Guest/User
</td>
<td>
提供有效帳號資料或憑證
</td>
<td>
建立會員／登入工作階段
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-002
</td>
<td>
個人 Profile 維護
</td>
<td>
User
</td>
<td>
本人已登入
</td>
<td>
儲存更新的必要基本資料；主辦人共用此 Profile
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-003
</td>
<td>
權限控管
</td>
<td>
系統
</td>
<td>
使用者請求受限操作
</td>
<td>
依角色、活動關係、狀態及存取資格允許或拒絕
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-004
</td>
<td>
停權及恢復
</td>
<td>
Admin
</td>
<td>
管理員已登入且選定會員
</td>
<td>
更新帳號可用狀態並限制停權者操作
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-005
</td>
<td>
停權後關聯處置
</td>
<td>
系統/Admin
</td>
<td>
會員被停權
</td>
<td>
未開始活動的有效報名／候補取消；可用時遞補；有共同主辦者續管，否則管理員評估下架
</td>
<td>
Must
</td>
</tr>
</table>

### M02 活動探索與收藏

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-006
</td>
<td>
公開列表及詳情
</td>
<td>
Guest/User
</td>
<td>
存在已發布 Public 活動
</td>
<td>
顯示可公開的活動及詳細資料
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-007
</td>
<td>
搜尋與條件篩選
</td>
<td>
Guest/User
</td>
<td>
存在公開活動
</td>
<td>
依關鍵字、分類、日期及地區篩選結果；排除受限活動
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-008
</td>
<td>
切換排序
</td>
<td>
Guest/User
</td>
<td>
公開活動列表有結果
</td>
<td>
依活動日期或發布時間排序
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-009
</td>
<td>
活動分類及類型顯示
</td>
<td>
Guest/User
</td>
<td>
活動已設定類型及分類
</td>
<td>
列表與詳情顯示活動類型、分類
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-010
</td>
<td>
收藏與取消收藏
</td>
<td>
User
</td>
<td>
登入且有可存取的活動
</td>
<td>
新增或移除本人收藏關聯
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-011
</td>
<td>
收藏清單
</td>
<td>
User
</td>
<td>
登入
</td>
<td>
顯示本人可存取的已收藏活動
</td>
<td>
Must
</td>
</tr>
</table>

### M03 活動建立與治理

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-012
</td>
<td>
活動草稿建立
</td>
<td>
User
</td>
<td>
會員有效且登入
</td>
<td>
產生包含名稱、介紹、地點、時間、類型、分類的新草稿
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-013
</td>
<td>
設定存取與審核
</td>
<td>
Owner
</td>
<td>
擁有活動草稿
</td>
<td>
選擇 Public／Private Room／Invitation-only 及 Auto／Manual
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-014
</td>
<td>
建立房間代碼
</td>
<td>
Owner
</td>
<td>
活動為 Private Room
</td>
<td>
儲存主辦人設定的六位數字房間號碼並驗證有效性
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-015
</td>
<td>
設定截止與名額
</td>
<td>
Owner
</td>
<td>
編輯草稿或允許修改的活動
</td>
<td>
設定報名截止、活動開始前 1–48 小時停止遞補及取消；Public／Private Room 設名額；驗證報名截止不晚於停止遞補
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-016
</td>
<td>
發布活動
</td>
<td>
Owner
</td>
<td>
必要欄位完整且條件有效
</td>
<td>
從草稿轉為可依存取模式查看／報名的已發布活動
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-017
</td>
<td>
編輯活動
</td>
<td>
Owner/Co-organizer
</td>
<td>
為該活動授權主辦方且狀態允許
</td>
<td>
更新活動可修改資料；維護既有報名與名額一致性
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-018
</td>
<td>
取消已發布活動
</td>
<td>
Owner/Co-organizer
</td>
<td>
活動已發布且允許取消
</td>
<td>
標記取消、停止報名與遞補、保留紀錄並通知相關會員
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-019
</td>
<td>
刪除草稿
</td>
<td>
Owner
</td>
<td>
為原始主辦人且活動未發布
</td>
<td>
移除草稿；共同主辦人不能刪除
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-020
</td>
<td>
管理共同主辦人
</td>
<td>
Owner
</td>
<td>
原始主辦人管理自己的活動
</td>
<td>
指定或移除共同主辦人；不得移除原始主辦人
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-021
</td>
<td>
共同主辦授權操作
</td>
<td>
Co-organizer
</td>
<td>
已被指定為該活動共同主辦
</td>
<td>
可編輯、取消、審核及簽到；不得刪除或調整共同主辦名單
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-022
</td>
<td>
我的主辦活動
</td>
<td>
Owner/Co-organizer
</td>
<td>
已登入
</td>
<td>
顯示有權管理的活動及狀態
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-023
</td>
<td>
活動狀態轉換
</td>
<td>
系統/主辦方
</td>
<td>
達開始、結束、截止時間或發生取消／下架
</td>
<td>
正確轉換草稿、開放報名、截止、進行中、已結束、已取消／下架；終止狀態不得重啟
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-024
</td>
<td>
再辦一次
</td>
<td>
Owner
</td>
<td>
存在本人原活動
</td>
<td>
建立新活動 ID 及草稿，複製基本設定、共同主辦人、房間設定與邀請名單；不複製報名簽到評論
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-025
</td>
<td>
重辦邀請重建
</td>
<td>
系統
</td>
<td>
對邀請制活動執行再辦一次
</td>
<td>
為新活動產生新邀請紀錄／連結，受邀者重新決定接受或拒絕
</td>
<td>
Must
</td>
</tr>
</table>

### M04 存取與邀請

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-026
</td>
<td>
Private Room 存取
</td>
<td>
User
</td>
<td>
登入並提交房間號碼
</td>
<td>
正確六位數代碼驗證後才可查看詳情與報名
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-027
</td>
<td>
指定名單建立邀請
</td>
<td>
Owner
</td>
<td>
活動為 Invitation-only 且受邀會員存在
</td>
<td>
產生綁定帳號的有效邀請及系統邀請連結
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-028
</td>
<td>
邀請接受／拒絕
</td>
<td>
User
</td>
<td>
登入且持有效本人邀請
</td>
<td>
更新邀請狀態；接受後始可申請報名但未自動取得資格
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-029
</td>
<td>
邀請撤銷
</td>
<td>
Owner/系統
</td>
<td>
存在有效邀請
</td>
<td>
撤銷存取資格、取消已成立報名並通知；無候補遞補
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-030
</td>
<td>
受限資料存取防護
</td>
<td>
系統
</td>
<td>
查詢、連結及 API 請求
</td>
<td>
阻止未授權查看私人／邀請制活動及參與資料
</td>
<td>
Must
</td>
</tr>
</table>

### M05 報名與候補

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-031
</td>
<td>
建立報名
</td>
<td>
User
</td>
<td>
登入、非主辦方、具活動存取資格、未逾報名截止且無重複有效報名
</td>
<td>
以會員基本資料建立對應報名紀錄
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-032
</td>
<td>
Auto 報名分流
</td>
<td>
系統
</td>
<td>
審核方式 Auto 且申請有效
</td>
<td>
Public／Private Room 有名額核准、額滿提示後候補；Invitation-only 直接核准且不受名額限制
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-033
</td>
<td>
Manual 報名待審
</td>
<td>
系統
</td>
<td>
審核方式 Manual 且申請有效
</td>
<td>
建立 PENDING；不占正式名額、不影響遞補
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-034
</td>
<td>
人工審核結果
</td>
<td>
Owner/Co-organizer
</td>
<td>
為活動主辦方且存在 PENDING
</td>
<td>
可拒絕，或核准後依名額轉 APPROVED／WAITLISTED；Invitation-only 核准後直接 APPROVED
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-035
</td>
<td>
原始報名時間候補順位
</td>
<td>
系統
</td>
<td>
存在審核通過的 WAITLISTED
</td>
<td>
依原始報名時間排序；不以審核通過時間排序
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-036
</td>
<td>
自動遞補
</td>
<td>
系統
</td>
<td>
名額釋出、候補存在且未達停止遞補時刻
</td>
<td>
跳過 PENDING，依合格候補順位轉 APPROVED、更新名額並產生站內通知
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-037
</td>
<td>
名額併發一致性
</td>
<td>
系統
</td>
<td>
多人同時報名、核准或取消／遞補
</td>
<td>
Public／Private Room 核准數不超出上限且不重複占名額
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-038
</td>
<td>
報名狀態與查詢
</td>
<td>
User
</td>
<td>
登入
</td>
<td>
查看本人 PENDING／APPROVED／REJECTED／WAITLISTED／CANCELLED 等狀態與可用候補順位
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-039
</td>
<td>
取消報名
</td>
<td>
User
</td>
<td>
本人有效報名且尚未簽到，尚未達共同取消／停止遞補截止
</td>
<td>
取消有效報名並視名額釋出觸發自動遞補
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-040
</td>
<td>
停止報名與遞補
</td>
<td>
系統
</td>
<td>
達主辦方設定時間
</td>
<td>
報名截止拒絕新申請；活動前 1–48 小時到點停止取消與自動遞補
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-041
</td>
<td>
禁止主辦方自報
</td>
<td>
系統
</td>
<td>
會員為該活動 Owner 或 Co-organizer
</td>
<td>
拒絕建立有效報名
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-042
</td>
<td>
邀請制無名額候補
</td>
<td>
系統
</td>
<td>
活動為 Invitation-only
</td>
<td>
不執行名額上限、WAITLISTED 與遞補
</td>
<td>
Must
</td>
</tr>
</table>

### M06 獨立時間調查

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-043
</td>
<td>
建立調查
</td>
<td>
User
</td>
<td>
登入
</td>
<td>
建立獨立調查、截止時間、候選連續或不連續日期及每日範圍
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-044
</td>
<td>
調查存取模式
</td>
<td>
建立者/系統
</td>
<td>
建立調查
</td>
<td>
支援 Public、私人六位數房間碼或指定帳號系統邀請連結
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-045
</td>
<td>
填寫可行時段
</td>
<td>
User
</td>
<td>
登入、符合調查存取條件且未截止
</td>
<td>
以 30 分鐘格點選／拖曳，提交或修改本人可行時段
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-046
</td>
<td>
調查截止
</td>
<td>
系統
</td>
<td>
到達截止時間
</td>
<td>
停止提交及修改，保留查詢結果
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-047
</td>
<td>
熱度圖與統計
</td>
<td>
建立者
</td>
<td>
具調查管理權且有回覆
</td>
<td>
查看時段顏色深淺、參加人數及統計表
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-048
</td>
<td>
從調查建立活動
</td>
<td>
建立者
</td>
<td>
有調查資料且使用建立活動
</td>
<td>
由建立者選取日期、起迄時間帶入全新活動草稿預設值；不執行系統拍板
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-049
</td>
<td>
調查資料重用
</td>
<td>
建立者
</td>
<td>
存在已建立調查
</td>
<td>
同一調查可供多次建立新活動參考
</td>
<td>
Must
</td>
</tr>
</table>

### M07 簽到

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-050
</td>
<td>
產生活動簽到碼
</td>
<td>
系統
</td>
<td>
活動已建立
</td>
<td>
建立該活動專屬靜態 QR Code
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-051
</td>
<td>
簽到窗口驗證
</td>
<td>
系統/主辦方
</td>
<td>
主辦方開啟簽到
</td>
<td>
正常活動於開始前 30 分鐘至結束前 30 分鐘可簽到；活動未滿 60 分鐘可至結束
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-052
</td>
<td>
掃碼自助簽到
</td>
<td>
Participant
</td>
<td>
登入、已核准報名且在有效簽到時段
</td>
<td>
驗證後記錄首次簽到並顯示成功頁；拒絕重複記錄
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-053
</td>
<td>
人工簽到
</td>
<td>
Owner/Co-organizer
</td>
<td>
有效簽到窗口且參與者已核准
</td>
<td>
代參與者記錄簽到、操作者與時間
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-054
</td>
<td>
即時報到名單
</td>
<td>
Owner/Co-organizer
</td>
<td>
具該活動管理權
</td>
<td>
顯示已核准者的簽到情形與更新結果
</td>
<td>
Must
</td>
</tr>
</table>

### M08 討論與評價

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-055
</td>
<td>
公開活動分享
</td>
<td>
Participant
</td>
<td>
活動已結束、本人核准報名且成功簽到
</td>
<td>
發表一篇含 1–5 星評分及不超過 300 字文字的公開貼文
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-056
</td>
<td>
發文唯一性與重發
</td>
<td>
系統
</td>
<td>
會員請求對同活動發文
</td>
<td>
同一會員同活動最多一篇有效文；自刪後可再發，遭 Admin 刪除不可再發
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-057
</td>
<td>
本人編輯／刪除
</td>
<td>
貼文作者
</td>
<td>
登入且為本人可操作貼文
</td>
<td>
允許修改或自行刪除並保留必要狀態
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-058
</td>
<td>
公開資訊遮罩
</td>
<td>
系統
</td>
<td>
公開討論板呈現活動貼文
</td>
<td>
Public 顯示活動介紹／詳情連結；私人及邀請制只露活動名稱、主辦人公開 Profile 與貼文／評分
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-059
</td>
<td>
討論板閱讀
</td>
<td>
Guest/User
</td>
<td>
有公開貼文
</td>
<td>
能瀏覽公開貼文與評分；不提供貼文下留言
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-060
</td>
<td>
檢舉評論
</td>
<td>
User
</td>
<td>
登入且貼文可見
</td>
<td>
建立評論檢舉案件，供 Admin 處置
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-061
</td>
<td>
管理員移除貼文
</td>
<td>
Admin
</td>
<td>
管理員已登入、貼文需處置
</td>
<td>
標記管理刪除及原因；封鎖作者對同活動再次發文
</td>
<td>
Must
</td>
</tr>
</table>

### M09 通知與治理

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-062
</td>
<td>
站內通知事件
</td>
<td>
系統
</td>
<td>
核准／拒絕、候補成功、邀請／撤銷、取消／下架、時間異動等事件發生
</td>
<td>
建立正確收件人的站內通知；不含付款退款分帳事件
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-063
</td>
<td>
通知列表及已讀
</td>
<td>
User
</td>
<td>
登入
</td>
<td>
查看本人通知並更新已讀狀態
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-064
</td>
<td>
檢舉活動
</td>
<td>
User
</td>
<td>
登入且活動可見
</td>
<td>
提供原因與說明，建立活動檢舉
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-065
</td>
<td>
處理檢舉
</td>
<td>
Admin
</td>
<td>
管理員登入且存在案件
</td>
<td>
查看檢舉、調整處理狀態、記錄處置結果
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-066
</td>
<td>
下架與停權治理
</td>
<td>
Admin
</td>
<td>
管理員有治理原因
</td>
<td>
下架活動（不可恢復）、停權或恢復會員，保留處理原因與重要紀錄
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-067
</td>
<td>
分類與檢舉原因維護
</td>
<td>
Admin
</td>
<td>
管理員登入
</td>
<td>
新增／修改／停用分類與檢舉原因選項
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-068
</td>
<td>
稽核關鍵操作
</td>
<td>
系統
</td>
<td>
發生下架、停權、活動取消、人工簽到、重要管理操作
</td>
<td>
保留操作者、時間及目標紀錄
</td>
<td>
Must
</td>
</tr>
</table>

### M10 最新增跨模組操作

<table fit-page-width="true" header-row="true">
<tr>
<td>
FR 編號
</td>
<td>
功能
</td>
<td>
角色
</td>
<td>
前置條件
</td>
<td>
預期結果／驗收依據
</td>
<td>
優先度
</td>
</tr>
<tr>
<td>
FR-069
</td>
<td>
主辦方提前截止報名
</td>
<td>
現任 Owner
</td>
<td>
活動報名中且尚未到原定截止
</td>
<td>
二次確認後立即截止、記錄原截止與執行人；不可重新開放
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-070
</td>
<td>
人工取消申請審核與自動生效
</td>
<td>
Owner/Co-organizer/系統
</td>
<td>
會員於合法窗口提出申請
</td>
<td>
12小時、活動當天00:00、簽到開始取最早；逾時未決自動核准並釋放名額
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-071
</td>
<td>
遞補邀請接受及保留名額
</td>
<td>
系統/User
</td>
<td>
截止前自動發出或簽到前人工發出邀請
</td>
<td>
暫保名額、需本人接受、拒絕或到期釋放；到期後合法期限內邀下一位
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-072
</td>
<td>
人工遞補與人工加入
</td>
<td>
Owner/Co-organizer/User
</td>
<td>
遞補截止後且 QR 尚未開放
</td>
<td>
主辦方選候補或符合資格會員；本人確認才核准；12小時或簽到開始取早，禁止超額
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-073
</td>
<td>
主辦權移轉
</td>
<td>
系統/Admin
</td>
<td>
現任 Owner 停權
</td>
<td>
一位合格 Co-organizer 自動接任；多位 Admin 指派；等待期舊授權維持；完整稽核
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-074
</td>
<td>
發送活動公告
</td>
<td>
Owner/Co-organizer
</td>
<td>
活動未下架且有相關收件者
</td>
<td>
發送自訂標題／內容站內公告給相應報名者，記錄來源、時間、送達／已讀
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-075
</td>
<td>
私人房間碼換碼及存取延續
</td>
<td>
現任 Owner/系統
</td>
<td>
Private Room 且合法修改房間碼
</td>
<td>
核准／待審／候補者維持免重驗，其他人須用新碼並受試次限制
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-076
</td>
<td>
待審與候補關閉處理
</td>
<td>
系統
</td>
<td>
QR 簽到開始
</td>
<td>
一般 PENDING／WAITLISTED 及邀請不再轉 APPROVED，保留結果與歷史；到期請求只結案一次
</td>
<td>
Must
</td>
</tr>
<tr>
<td>
FR-077
</td>
<td>
Admin 進行中活動行政處置
</td>
<td>
Admin
</td>
<td>
開放簽到、進行中或已結束且有治理原因
</td>
<td>
可強制下架並公告；已結束不得轉成取消；保留簽到／評論歷史並隱藏下架活動公開評論
</td>
<td>
Must
</td>
</tr>
</table>

## 四、業務規則權威清單（BR-001～BR-038）

<table fit-page-width="true" header-row="true">
<tr>
<td>
BR
</td>
<td>
規則主題
</td>
<td>
約束與判定
</td>
<td>
對應 FR
</td>
</tr>
<tr>
<td>
BR-001
</td>
<td>
角色及授權
</td>
<td>
RBAC＋活動擁有權＋存取／狀態後端驗證；主辦方不自報
</td>
<td>
FR-003, FR-041
</td>
</tr>
<tr>
<td>
BR-002
</td>
<td>
主辦權移轉
</td>
<td>
Owner 停權：1位合格共同主辦自動接任；2位以上 Admin 指派；0位下架未結束活動
</td>
<td>
FR-005, FR-073
</td>
</tr>
<tr>
<td>
BR-003
</td>
<td>
接任等待期
</td>
<td>
Owner 專屬操作暫停，但報名、審核、共同主辦原授權不中斷
</td>
<td>
FR-020, FR-073
</td>
</tr>
<tr>
<td>
BR-004
</td>
<td>
任命互斥
</td>
<td>
已簽到者不得被任命為共同主辦；任命時終止有效報名，解除任命不恢復
</td>
<td>
FR-020, FR-041
</td>
</tr>
<tr>
<td>
BR-005
</td>
<td>
固定三種存取
</td>
<td>
Public 公開；Private Room 六位碼；Invitation-only 帳號綁定且先接受邀請再申請
</td>
<td>
FR-013, FR-026–030
</td>
</tr>
<tr>
<td>
BR-006
</td>
<td>
邀請制無候補
</td>
<td>
Invitation-only 無名額限制、自動遞補或候補；可 Auto／Manual 審核
</td>
<td>
FR-032, FR-042
</td>
</tr>
<tr>
<td>
BR-007
</td>
<td>
房間碼資格
</td>
<td>
改碼後 APPROVED、PENDING、WAITLISTED 免重驗；其他須每次驗證新碼
</td>
<td>
FR-014, FR-075
</td>
</tr>
<tr>
<td>
BR-008
</td>
<td>
邀請重試
</td>
<td>
拒絕邀請後可重邀，撤銷邀請終止有效報名；被拒報名後重新接受新有效邀請可再申請
</td>
<td>
FR-027–029
</td>
</tr>
<tr>
<td>
BR-009
</td>
<td>
時間先後
</td>
<td>
報名開始 \< 報名結束 ≤ 活動開始−90分鐘 \< 活動開始 \< 活動結束
</td>
<td>
FR-015, FR-016
</td>
</tr>
<tr>
<td>
BR-010
</td>
<td>
固定截止
</td>
<td>
自動遞補截止＝活動開始−24小時；QR 簽到＝開始−30分鐘至活動結束
</td>
<td>
FR-040, FR-051
</td>
</tr>
<tr>
<td>
BR-011
</td>
<td>
報名與遞補獨立
</td>
<td>
報名時間可晚於自動遞補截止；報名開始若也晚於截止，該活動不自動遞補
</td>
<td>
FR-015, FR-036
</td>
</tr>
<tr>
<td>
BR-012
</td>
<td>
編輯時間
</td>
<td>
草稿可調整；報名中僅可延長結束，不超過開始前90分鐘；報名截止後不可再改時間／重新開放
</td>
<td>
FR-017
</td>
</tr>
<tr>
<td>
BR-013
</td>
<td>
提前截止
</td>
<td>
僅現任 Owner 在報名中且未過截止可經二次確認提前結束，不能回復
</td>
<td>
FR-069
</td>
</tr>
<tr>
<td>
BR-014
</td>
<td>
衍生重算
</td>
<td>
早期合法修改活動開始時間須重算 QR、候補與相關期限
</td>
<td>
FR-015, FR-017
</td>
</tr>
<tr>
<td>
BR-015
</td>
<td>
簽到關閉報名
</td>
<td>
QR 開始後不得新報名、取消、一般審核、自動／人工遞補
</td>
<td>
FR-023, FR-076
</td>
</tr>
<tr>
<td>
BR-016
</td>
<td>
取消起點
</td>
<td>
活動前 >48 小時且非當天可自由取消；48h內非當天須人工申請；當天不可新提
</td>
<td>
FR-039
</td>
</tr>
<tr>
<td>
BR-017
</td>
<td>
取消逾時
</td>
<td>
待審取消依申請+12h、活動日00:00、QR開始取最早，自動核准並釋位，不於當天自動遞補
</td>
<td>
FR-070
</td>
</tr>
<tr>
<td>
BR-018
</td>
<td>
取消拒絕
</td>
<td>
同一筆有效報名遭拒取消後不得再重複申請
</td>
<td>
FR-039
</td>
</tr>
<tr>
<td>
BR-019
</td>
<td>
報名有效性
</td>
<td>
不同活動可多筆；同活動不得有重複有效報名；歷史取消／拒絕保留
</td>
<td>
FR-031, FR-038
</td>
</tr>
<tr>
<td>
BR-020
</td>
<td>
人工審核
</td>
<td>
Manual 先 PENDING，不占名額；核准時才檢查名額及順位；最晚於 QR 開始前審核
</td>
<td>
FR-033–034
</td>
</tr>
<tr>
<td>
BR-021
</td>
<td>
FIFO 候補
</td>
<td>
自動遞補以原始報名時間排序；PENDING 不阻塞合格 WAITLISTED
</td>
<td>
FR-035
</td>
</tr>
<tr>
<td>
BR-022
</td>
<td>
遞補邀請確認
</td>
<td>
邀請須會員接受才 APPROVED；發出後保留名額；拒絕／到期失去該次順位
</td>
<td>
FR-036, FR-071
</td>
</tr>
<tr>
<td>
BR-023
</td>
<td>
自動發送截止
</td>
<td>
活動前24h起不得發新自動邀請，之前已發的繼續有效至自身期限
</td>
<td>
FR-040, FR-071
</td>
</tr>
<tr>
<td>
BR-024
</td>
<td>
自動邀請有效期限
</td>
<td>
邀請發出+12h或活動當天00:00取早；拒絕／到期仍在自動期內才繼續邀下位
</td>
<td>
FR-071
</td>
</tr>
<tr>
<td>
BR-025
</td>
<td>
人工邀請期限
</td>
<td>
遞補截止後至 QR 前可人工選候補或符合資格會員；本人確認後核准；發出+12h或 QR 開始取早
</td>
<td>
FR-072
</td>
</tr>
<tr>
<td>
BR-026
</td>
<td>
逾期人工順位
</td>
<td>
自動遞補截止後人工選擇不受 FIFO 先後拘束，仍保留原順位
</td>
<td>
FR-035, FR-072
</td>
</tr>
<tr>
<td>
BR-027
</td>
<td>
容量不變條件
</td>
<td>
APPROVED 人數 + 有效邀請保留名額 ≤ capacity；拒絕或逾期原子性釋位
</td>
<td>
FR-037, FR-071
</td>
</tr>
<tr>
<td>
BR-028
</td>
<td>
報名期限
</td>
<td>
Owner 可在報名中延後截止或主動提前截止；一經 CLOSED 不得重新開放
</td>
<td>
FR-017, FR-069
</td>
</tr>
<tr>
<td>
BR-029
</td>
<td>
特殊取消下架
</td>
<td>
已結束活動不可轉取消；QR 開啟／進行中有事由交 Admin 下架並通知
</td>
<td>
FR-018, FR-066, FR-077
</td>
</tr>
<tr>
<td>
BR-030
</td>
<td>
停權歷史
</td>
<td>
解除停權不恢復既有報名；已結束活動與簽到、評論歷史不因停權改變
</td>
<td>
FR-005, FR-066
</td>
</tr>
<tr>
<td>
BR-031
</td>
<td>
簽到唯一
</td>
<td>
QR 靜態且僅已核准會員在合法窗口簽到；同人同活動一次；人工簽到留操作人
</td>
<td>
FR-050–054
</td>
</tr>
<tr>
<td>
BR-032
</td>
<td>
私人評論遮罩
</td>
<td>
Private／Invitation-only 的公開分享不露地點、名單與受限詳情
</td>
<td>
FR-055–059
</td>
</tr>
<tr>
<td>
BR-033
</td>
<td>
評論重發
</td>
<td>
每人每活動一有效篇，作者自刪可再發；Admin 刪除後不得重發
</td>
<td>
FR-056–061
</td>
</tr>
<tr>
<td>
BR-034
</td>
<td>
下架評論
</td>
<td>
下架活動的公開評論同步隱藏，保留稽核與歷史紀錄
</td>
<td>
FR-061, FR-066
</td>
</tr>
<tr>
<td>
BR-035
</td>
<td>
站內通知公告
</td>
<td>
核准、拒絕、邀請、取消、下架、異動及客製公告均依授權對象建立站內通知
</td>
<td>
FR-062, FR-074
</td>
</tr>
<tr>
<td>
BR-036
</td>
<td>
時間調查獨立
</td>
<td>
TIME\_POLL 獨立於 EVENT，不系統拍板；30分鐘格、可重用調查建新草稿
</td>
<td>
FR-043–049
</td>
</tr>
<tr>
<td>
BR-037
</td>
<td>
資料與稽核
</td>
<td>
重要授權、下架、人工簽到、移轉、候補邀請及取消處置留痕；不可用物理刪除破壞追溯
</td>
<td>
FR-068
</td>
</tr>
<tr>
<td>
BR-038
</td>
<td>
截止競合
</td>
<td>
同刻接受／到期／取消／簽到只允許一次合法狀態結案，交易與資料一致性高於介面顯示
</td>
<td>
FR-037, FR-068
</td>
</tr>
</table>

## 五、非功能需求權威清單（NFR-001～NFR-014）

原有 14 項 NFR 全數保留；「待定量化」不代表已經通過驗收。

<table fit-page-width="true" header-row="true">
<tr>
<td>
NFR
</td>
<td>
品質屬性
</td>
<td>
需求規格
</td>
<td>
驗證方式
</td>
<td>
優先度
</td>
<td>
確認程度
</td>
</tr>
<tr>
<td>
NFR-001
</td>
<td>
安全：身分驗證
</td>
<td>
所有需要登入的頁面與 API 應驗證登入及帳號狀態；密碼只儲存安全雜湊，不得儲存明文
</td>
<td>
測試未登入／停權者存取管理及參與 API 均遭拒；檢視資料庫不出現明文密碼
</td>
<td>
Must
</td>
<td>
已確認方向
</td>
</tr>
<tr>
<td>
NFR-002
</td>
<td>
安全：存取授權
</td>
<td>
後端應依活動模式、有效邀請或房間驗證，以及活動擁有權限制資料讀寫，不得只依前端隱藏
</td>
<td>
以未獲邀帳號及未輸入房間碼的 API 請求測試，均無法取得受限活動內容
</td>
<td>
Must
</td>
<td>
已確認方向
</td>
</tr>
<tr>
<td>
NFR-003
</td>
<td>
資料一致性
</td>
<td>
名額分配、候補遞補、邀請撤銷及取消報名應在原子性交易或等效機制下維護一致
</td>
<td>
並行模擬核准／取消／遞補，無超額、重複有效報名或錯誤順位
</td>
<td>
Must
</td>
<td>
已確認方向
</td>
</tr>
<tr>
<td>
NFR-004
</td>
<td>
個資與最小揭露
</td>
<td>
僅處理必要註冊基本資料；一般使用者不可看他人報名名單、聯絡資訊或非公開活動詳情；不使用舊版 90 天強制清除
</td>
<td>
測試不同角色瀏覽列表、討論板、會員資料及 API，敏感欄位不可被越權取得
</td>
<td>
Must
</td>
<td>
已確認方向
</td>
</tr>
<tr>
<td>
NFR-005
</td>
<td>
稽核與可追溯性
</td>
<td>
對人工簽到、停權／恢復、活動取消／下架及管理員刪文保留操作者、時間、目標與動作
</td>
<td>
執行指定操作後，能在資料庫或管理介面查到對應稽核紀錄
</td>
<td>
Must
</td>
<td>
已確認方向
</td>
</tr>
<tr>
<td>
NFR-006
</td>
<td>
可用性：響應式 Web
</td>
<td>
系統應能在桌面與手機瀏覽器操作核心報名、時間調查、QR 登入簽到流程；不開發原生 App
</td>
<td>
以桌面與行動裝置瀏覽器手動完成核心端到端流程
</td>
<td>
Must
</td>
<td>
已確認方向
</td>
</tr>
<tr>
<td>
NFR-007
</td>
<td>
互動一致性與錯誤回饋
</td>
<td>
對滿額候補、審核待處理、權限不足、截止與簽到失敗應提供清楚的狀態與原因提示
</td>
<td>
針對上述例外測試介面可顯示明確結果，而非空白或誤顯示成功
</td>
<td>
Must
</td>
<td>
已確認方向
</td>
</tr>
<tr>
<td>
NFR-008
</td>
<td>
可維護性與測試性
</td>
<td>
關鍵角色授權、名額／候補、時間截止及貼文重發規則需分離成可測試的業務邏輯並具有自動化測試
</td>
<td>
提交對應成功／失敗測試案例，開發團隊可重跑測試
</td>
<td>
Should
</td>
<td>
建議驗收要求
</td>
</tr>
<tr>
<td>
NFR-009
</td>
<td>
效能：一般操作回應
</td>
<td>
在明確記錄的測試環境與資料量下，活動列表、詳情與查詢應符合團隊設定的回應時間目標
</td>
<td>
於測試計畫訂出資料量與 P95 回應時間並實測；數值目前未定
</td>
<td>
Should
</td>
<td>
待定量化
</td>
</tr>
<tr>
<td>
NFR-010
</td>
<td>
效能：候補與站內通知
</td>
<td>
遞補後狀態及相關通知應在合理時間內可查詢，且不要求外部 Email／推播服務
</td>
<td>
於測試計畫制定通知延遲目標與壓力情境，驗證狀態及通知對應
</td>
<td>
Should
</td>
<td>
待定量化
</td>
</tr>
<tr>
<td>
NFR-011
</td>
<td>
安全：房間號碼驗證
</td>
<td>
六位數房間號碼須由後端驗證及限制異常重試；系統需提示碼錯誤，不能視房間號碼為使用者身分憑證
</td>
<td>
未登入、錯碼及異常多次重試的請求不獲授權；具體限流閾值待設計
</td>
<td>
Must
</td>
<td>
已確認方向
</td>
</tr>
<tr>
<td>
NFR-012
</td>
<td>
已知風險：靜態 QR
</td>
<td>
MVP 採靜態 QR Code，不提供定位、防轉傳或動態輪換保證，不得宣稱已證實實體到場
</td>
<td>
需求／測試文件列出轉傳風險；簽到仍依會員身分及有效窗口驗證
</td>
<td>
Must
</td>
<td>
已確認限制
</td>
</tr>
<tr>
<td>
NFR-013
</td>
<td>
相容性
</td>
<td>
核心功能須支援團隊選定之主流瀏覽器及版本；版本清單依測試環境決定
</td>
<td>
列測試瀏覽器版本並完成相同核心流程驗證
</td>
<td>
Should
</td>
<td>
待細化
</td>
</tr>
<tr>
<td>
NFR-014
</td>
<td>
資料保留與復原
</td>
<td>
正式部署前應決定資料備份、還原與個資保留原則，不能沿用被取消的 90 天自動清除條款
</td>
<td>
完成備份／還原及資料保留決策後再訂可量測驗收條件
</td>
<td>
Should
</td>
<td>
待確認
</td>
</tr>
</table>

## 六、狀態轉換表（權威流程基準）

<table fit-page-width="true" header-row="true">
<tr>
<td>
實體
</td>
<td>
轉換
</td>
<td>
觸發
</td>
<td>
限制／檢查
</td>
<td>
結果
</td>
</tr>
<tr>
<td>
EVENT
</td>
<td>
DRAFT → SCHEDULED
</td>
<td>
Owner 發布且 R\_s 尚未到
</td>
<td>
欄位合法／帳號有效
</td>
<td>
顯示預告，未能報名
</td>
</tr>
<tr>
<td>
EVENT
</td>
<td>
DRAFT/SCHEDULED → OPEN
</td>
<td>
到 R\_s 或發布時已在報名期間
</td>
<td>
R\_s≤now\<R\_e 且未人工提前截止
</td>
<td>
允許報名
</td>
</tr>
<tr>
<td>
EVENT
</td>
<td>
OPEN → CLOSED
</td>
<td>
到 R\_e 或 Owner 提前截止
</td>
<td>
Owner 須二次確認；人工提前截止不可回復
</td>
<td>
停止一般新申請
</td>
</tr>
<tr>
<td>
EVENT
</td>
<td>
CLOSED → CHECKIN\_OPEN
</td>
<td>
到 E\_s−30分鐘
</td>
<td>
未取消／下架
</td>
<td>
停止報名、審核、人工加入、取消
</td>
</tr>
<tr>
<td>
EVENT
</td>
<td>
CHECKIN\_OPEN → ONGOING
</td>
<td>
到 E\_s
</td>
<td>
活動仍有效
</td>
<td>
簽到持續至 E\_e
</td>
</tr>
<tr>
<td>
EVENT
</td>
<td>
ONGOING → ENDED
</td>
<td>
到 E\_e
</td>
<td>
合法活動
</td>
<td>
保留簽到、開啟合法評論
</td>
</tr>
<tr>
<td>
EVENT
</td>
<td>
可取消早期狀態 → CANCELLED
</td>
<td>
Owner／共同主辦取消
</td>
<td>
未開放簽到
</td>
<td>
終止報名、邀請、通知
</td>
</tr>
<tr>
<td>
EVENT
</td>
<td>
非下架狀態 → TAKEN\_DOWN
</td>
<td>
Admin 行政處置
</td>
<td>
有治理理由
</td>
<td>
隱藏評論及活動，保留歷史
</td>
</tr>
<tr>
<td>
REGISTRATION
</td>
<td>
申請 → PENDING
</td>
<td>
Manual 申請
</td>
<td>
尚 OPEN、有存取權
</td>
<td>
不占名額
</td>
</tr>
<tr>
<td>
REGISTRATION
</td>
<td>
申請／PENDING → APPROVED
</td>
<td>
Auto 有空位／Manual 核准
</td>
<td>
容量含保留名額未超額；無候補優先衝突
</td>
<td>
占正式名額
</td>
</tr>
<tr>
<td>
REGISTRATION
</td>
<td>
申請／PENDING → WAITLISTED
</td>
<td>
額滿或有效保留滿額
</td>
<td>
Public／Private Room 合格
</td>
<td>
加入原始報名時間順位
</td>
</tr>
<tr>
<td>
REGISTRATION
</td>
<td>
PENDING → REJECTED
</td>
<td>
主辦方拒絕
</td>
<td>
QR 尚未開放
</td>
<td>
記錄審核原因
</td>
</tr>
<tr>
<td>
REGISTRATION
</td>
<td>
APPROVED／WAITLISTED → CANCELLED
</td>
<td>
本人合法取消／系統處置
</td>
<td>
依48h、日期與活動狀態
</td>
<td>
釋放相應名額
</td>
</tr>
<tr>
<td>
CANCEL\_REQ
</td>
<td>
無 → PENDING
</td>
<td>
活動前48小時內非當天提出
</td>
<td>
相同有效報名未曾拒絕；未開始簽到
</td>
<td>
等待主辦方審核
</td>
</tr>
<tr>
<td>
CANCEL\_REQ
</td>
<td>
PENDING → APPROVED/REJECTED
</td>
<td>
主辦方於截止前處理
</td>
<td>
未開始簽到
</td>
<td>
核准則報名取消，拒絕則仍有效
</td>
</tr>
<tr>
<td>
CANCEL\_REQ
</td>
<td>
PENDING → AUTO\_APPROVED
</td>
<td>
12h／活動日00:00／QR開始先到
</td>
<td>
仍未處理
</td>
<td>
取消報名並釋位，不重複執行
</td>
</tr>
<tr>
<td>
WAITLIST\_OFFER
</td>
<td>
WAITLISTED → PENDING
</td>
<td>
截止前自動或 QR 前人工邀請
</td>
<td>
可用名額／本人合格
</td>
<td>
暫保一名額
</td>
</tr>
<tr>
<td>
WAITLIST\_OFFER
</td>
<td>
PENDING → ACCEPTED
</td>
<td>
使用者於有效期接受
</td>
<td>
未開放簽到、本人資格及保留有效
</td>
<td>
正式 APPROVED
</td>
</tr>
<tr>
<td>
WAITLIST\_OFFER
</td>
<td>
PENDING → DECLINED/EXPIRED
</td>
<td>
拒絕或到期
</td>
<td>
原子釋放名額
</td>
<td>
截止前才繼續自動下一位
</td>
</tr>
<tr>
<td>
CHECK\_IN
</td>
<td>
無 → CHECKED\_IN
</td>
<td>
已核准會員掃碼或主辦方人工
</td>
<td>
QR窗口有效且無既有記錄
</td>
<td>
保留簽到方式／操作者
</td>
</tr>
</table>

## 七、六個子系統 ERD（概念邏輯模型）

> 以下 Entity／FK 與欄位為建模提案；PK、FK、基數邏輯可供討論與撰寫 SRS，<b>非已建置的實體資料庫 Schema</b>。圖中跨子系統的 USER、EVENT 可重複作為參照，不代表重複建表。正式 Schema 需補索引、資料型別及失效保留策略。

### 1. 帳號與主辦權

```mermaid
erDiagram
 USER ||--o{ EVENT : creates
 USER ||--o{ EVENT_ORGANIZER : assigned
 EVENT ||--o{ EVENT_ORGANIZER : has
 EVENT ||--o{ OWNERSHIP_TRANSFER : logs
 USER ||--o{ OWNERSHIP_TRANSFER : from_to
 USER { string user_id PK
 string email UK
 string password_hash
 string account_status }
 EVENT { string event_id PK
 string created_by FK
 string owner_id FK }
 EVENT_ORGANIZER { string event_id FK
 string user_id FK
 string role }
 OWNERSHIP_TRANSFER { string transfer_id PK
 string event_id FK
 string from_owner FK
 string to_owner FK
 datetime transferred_at }
```

### 2. 活動與私人房間

```mermaid
erDiagram
 CATEGORY ||--o{ EVENT : classifies
 USER ||--o{ EVENT : owns
 EVENT ||--o{ ROOM_ACCESS : grants
 USER ||--o{ ROOM_ACCESS : verifies
 EVENT { string event_id PK
 string category_id FK
 string owner_id FK
 datetime registration_start_at
 datetime registration_end_at
 datetime start_at
 datetime end_at
 string visibility
 string status
 int capacity }
 CATEGORY { string category_id PK
 string name }
 ROOM_ACCESS { string event_id FK
 string user_id FK
 datetime validated_at }
```

### 3. 報名取消候補與邀請

```mermaid
erDiagram
 USER ||--o{ REGISTRATION : makes
 EVENT ||--o{ REGISTRATION : accepts
 REGISTRATION ||--o{ CANCELLATION_REQUEST : requests
 REGISTRATION ||--o{ WAITLIST_OFFER : offered
 EVENT ||--o{ INVITATION : invites
 USER ||--o{ INVITATION : receives
 REGISTRATION { string registration_id PK
 string event_id FK
 string user_id FK
 string status
 datetime registered_at }
 CANCELLATION_REQUEST { string request_id PK
 string registration_id FK
 string status
 datetime deadline_at }
 WAITLIST_OFFER { string offer_id PK
 string registration_id FK
 string offer_type
 string status
 datetime expires_at }
 INVITATION { string invitation_id PK
 string event_id FK
 string invitee_id FK
 string status }
```

### 4. 獨立時間調查

```mermaid
erDiagram
 USER ||--o{ TIME_POLL : creates
 TIME_POLL ||--o{ POLL_DATE : proposes
 POLL_DATE ||--o{ AVAILABILITY : has
 USER ||--o{ AVAILABILITY : answers
 TIME_POLL ||--o{ POLL_INVITATION : restricts
 TIME_POLL { string poll_id PK
 string creator_id FK
 datetime deadline_at
 string access_mode }
 POLL_DATE { string poll_date_id PK
 string poll_id FK
 date candidate_date }
 AVAILABILITY { string availability_id PK
 string poll_date_id FK
 string user_id FK
 datetime slot_start }
 POLL_INVITATION { string invitation_id PK
 string poll_id FK
 string invitee_id FK }
```

### 5. 簽到收藏與評論

```mermaid
erDiagram
 EVENT ||--o{ REGISTRATION : has
 REGISTRATION ||--o| CHECK_IN : checked
 USER ||--o{ FAVORITE : saves
 EVENT ||--o{ FAVORITE : saved
 USER ||--o{ REVIEW : writes
 EVENT ||--o{ REVIEW : reviewed
 CHECK_IN { string checkin_id PK
 string registration_id FK
 string method
 datetime checked_at
 string operator_id FK }
 FAVORITE { string event_id FK
 string user_id FK }
 REVIEW { string review_id PK
 string event_id FK
 string author_id FK
 int rating
 string delete_source }
```

### 6. 通知治理及公告

```mermaid
erDiagram
 USER ||--o{ NOTIFICATION : receives
 EVENT ||--o{ ANNOUNCEMENT : publishes
 ANNOUNCEMENT ||--o{ NOTIFICATION : dispatches
 USER ||--o{ REPORT : submits
 REPORT_REASON ||--o{ REPORT : categorizes
 EVENT ||--o{ REPORT : target
 USER ||--o{ AUDIT_LOG : operates
 EVENT ||--o{ AUDIT_LOG : audited
 NOTIFICATION { string notification_id PK
 string user_id FK
 string announcement_id FK
 boolean is_read }
 ANNOUNCEMENT { string announcement_id PK
 string event_id FK
 string body }
 REPORT { string report_id PK
 string reporter_id FK
 string target_type
 string reason_id FK }
 REPORT_REASON { string reason_id PK
 string title }
 AUDIT_LOG { string log_id PK
 string operator_id FK
 string action
 datetime created_at }
```

## 八、非功能與建模假設／追溯注意

- <b>已確認：</b> H01 邀請接受與到期以伺服器及資料庫時間判斷、只結案一次；H02 有效保留名額占容量；H03 同一活動的名額併發交易一致；H04 逾時與狀態變更僅一次合法轉換。這是將既有 BR 落實為驗收約束。
- <b>設計假設（待開發驗證）：</b> 使用 PostgreSQL／SQLite 皆可但併發鎖語法不同；ERD 中的實體欄位、單表或多表實作細節、資料保留期間、P95 反應時間、支援瀏覽器版本及部署位置尚未由小組確認。
- <b>待補測試：</b> 當天00:00 與 QR 同時切換、候補邀請跨24h截止、候補順位插隊防護、Owner 停權等待 Admin 指派、Private Room 改碼、下架評論遮罩。所有新 FR 均須映射至少一成功與失敗測試。
- <b>規格差異與取代：</b> 原 V4.1 的活動前1–48h自選遞補截止、取消與遞補共用截止、無需接受的自動遞補、QR結束前30分鐘截止、報名截止可重開等均已由 V5.2 規則取代。

## 九、UML 與正式 SRS 文件對應

- Use Case Diagram：帳號與身分、活動建立與治理、報名／邀請／候補、獨立調查、簽到、評論與治理六組。
- 核心 Use Case 規格：活動建立及發布、會員報名、人工取消、候補邀請接受、QR 簽到、主辦權移轉。
- 泳道活動圖：會員申請→系統驗證→主辦審核→候補邀請／會員回覆→簽到。
- 類別圖：User、Event、Registration、WaitlistOffer、CancellationRequest、CheckIn 及相關服務。
- 循序圖：報名與名額保留、遞補邀請接受、人工取消逾時、QR 簽到。

> 版本維護：本頁為後續撰寫之權威需求基準；若要更改已確認規則，請在此頁同步修訂 FR、BR、狀態轉換、ERD 及測試對應。
