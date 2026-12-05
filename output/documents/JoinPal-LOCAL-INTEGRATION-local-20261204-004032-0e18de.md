# JoinPal 本機整合測試報告

**執行結果 `FAIL`。** 前端單元 32 項通過。runner 在 Windows CP950 終端輸出測試摘要時中止，後續檢查未執行。

- `run_id` `local-20261204-004032-0e18de`
- 時間 `2026-12-04 00:40:32 +0800` 至 `2026-12-04 00:40:34 +0800`（Asia/Taipei）
- Git 基線 `9792ab9389994fcd9964eaf4a02fcf511e0d8ca2`，工作區有本機變更
- 環境 Windows 10.0.26200、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md) §2、§4、§7

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| 前端單元（UT-01～03） | `PASS` | ℹ pass 32 | 2.53 秒 | [執行紀錄](../test-runs/local-20261204-004032-0e18de/01.log) |
| 執行入口 | `FAIL` | `UnicodeEncodeError` | — | — |
| 前端 build、後端隔離、schema、MySQL／Mailpit 整合 | `NOT_RUN` | 執行入口提前中止 | — | — |

## 執行指令

- 前端單元（UT-01～03），工作目錄 `code\frontend`，指令 `npm.cmd test`
