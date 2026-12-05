# 公開招募與報名：Mermaid 原始碼

對應[完整分析文件](../public-recruitment-use-cases-and-design-analysis.md)，分析日期 2026-11-05。
共 18 張圖：2 張使用案例圖、3 張泳道圖、13 張循序圖。
每個 `.mmd` 都可個別貼入支援 Mermaid 的編輯器；在 Markdown 中使用時，包在 mermaid 程式碼區塊內。

使用案例與泳道以 flowchart 近似 UML 概念；循序圖使用 sequenceDiagram。
圖中呈現現況，建議重構與模式角色對應請讀完整分析文件。

| 檔案 | 圖與使用案例 |
| --- | --- |
| [uc-d1.mmd](uc-d1.mmd) | UC-D1 帳號與身分 |
| [uc-d2.mmd](uc-d2.mmd) | UC-D2 公開招募與報名 |
| [sw-d1.mmd](sw-d1.mmd) | SW-D1 帳號註冊與驗證（PA-UC-01～03） |
| [sw-d2.mmd](sw-d2.mmd) | SW-D2 公開招募、Auto／Manual 與結果（UJ-1、UJ-2） |
| [sw-d3.mmd](sw-d3.mmd) | SW-D3 編輯已發布活動與地點通知（PA-UC-08） |
| [seq-01.mmd](seq-01.mmd) | SEQ-01／PA-UC-01 註冊帳號 |
| [seq-02.mmd](seq-02.mmd) | SEQ-02／PA-UC-02 驗證 Email／重寄 |
| [seq-03.mmd](seq-03.mmd) | SEQ-03／PA-UC-03 登入／登出 |
| [seq-04.mmd](seq-04.mmd) | SEQ-04／PA-UC-04 忘記密碼與重設 |
| [seq-05.mmd](seq-05.mmd) | SEQ-05／PA-UC-05 探索活動與詳情 |
| [seq-06.mmd](seq-06.mmd) | SEQ-06／PA-UC-06 建立／儲存草稿 |
| [seq-07.mmd](seq-07.mmd) | SEQ-07／PA-UC-07 發布活動 |
| [seq-08.mmd](seq-08.mmd) | SEQ-08／PA-UC-08 編輯已發布活動 |
| [seq-09.mmd](seq-09.mmd) | SEQ-09／PA-UC-09 查看主辦活動與名單 |
| [seq-10.mmd](seq-10.mmd) | SEQ-10／PA-UC-10 申請公開報名 |
| [seq-11.mmd](seq-11.mmd) | SEQ-11／PA-UC-11 人工審核 |
| [seq-12.mmd](seq-12.mmd) | SEQ-12／PA-UC-12 本人報名與候補順位 |
| [seq-13.mmd](seq-13.mmd) | SEQ-13／PA-UC-13 通知列表與已讀 |

驗證範圍：已核對圖數、23 項 FR、13 個 UC 與循序圖對應、區塊結構平衡、內部連結與 Markdown／mmd 內容一致。
尚未以 Mermaid parser 或圖形 renderer 執行，因此不宣稱已完成語法解析或視覺排版驗收。
本次未執行應用程式測試；既有驗收紀錄不是本次測試結果。
