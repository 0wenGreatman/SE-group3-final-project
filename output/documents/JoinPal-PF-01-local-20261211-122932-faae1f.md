# JoinPal PF-01 人員 B 執行報告

**執行結果 `PASS`。**

- `run_id` `local-20261211-122932-faae1f`
- 時間 `2026-12-11 12:29:32 +0800` 至 `2026-12-11 12:30:22 +0800`（Asia/Taipei）
- Git 基線 `9a19c6c32f9c9442b2c620a8c0074cd165c75d99`，工作區有本機變更
- 環境 Windows 10.0.26300、Node.js v24.14.0、Python 3.11.9
- 依據 [JoinPal 測試計畫](JoinPal-TEST-PLAN.md)。
- 案例名稱與狀態可由各項結果所附的本機執行紀錄查閱。

## 各項結果

| 檢查 | 狀態 | 結果 | 耗時 | 輸出 |
| --- | --- | --- | ---: | --- |
| Docker context | `PASS` | 結束碼 0 | 0.16 秒 | [執行紀錄](../test-runs/local-20261211-122932-faae1f/01.log) |
| Docker 引擎 | `PASS` | 結束碼 0 | 0.72 秒 | [執行紀錄](../test-runs/local-20261211-122932-faae1f/02.log) |
| 隔離 MySQL 8.4／Mailpit | `PASS` | 結束碼 0 | 14.12 秒 | [執行紀錄](../test-runs/local-20261211-122932-faae1f/03.log) |
| 隔離 MySQL 遷移 | `PASS` | 結束碼 0 | 3.11 秒 | [執行紀錄](../test-runs/local-20261211-122932-faae1f/04.log) |
| PF-01 | `PASS` | 結束碼 0 | 27.11 秒 | [執行紀錄](../test-runs/local-20261211-122932-faae1f/05.log) |
| 清理本次 Compose 專案 | `PASS` | 結束碼 0 | 2.36 秒 | [執行紀錄](../test-runs/local-20261211-122932-faae1f/06.log) |

## 執行指令

- Docker context，工作目錄 `.`，指令 `docker context inspect --format {{.Endpoints.docker.Host}}`
- Docker 引擎，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine info --format {{.ServerVersion}}`
- 隔離 MySQL 8.4／Mailpit，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261211-122932-faae1f -f tests/local-compose.yaml up -d --wait --wait-timeout 120`
- 隔離 MySQL 遷移，工作目錄 `code\backend`，指令 `.venv/Scripts/python.exe -m app.cli migrate`
- PF-01，工作目錄 `.`，指令 `./code/backend/.venv/Scripts/python.exe tests\system\person_b.py PF-01 --pilot`
- 清理本次 Compose 專案，工作目錄 `.`，指令 `docker --host npipe:////./pipe/dockerDesktopLinuxEngine compose --project-name joinpal-local-20261211-122932-faae1f -f tests/local-compose.yaml down --volumes`

## 驗收依據與取證

- 測試計畫 v1.4（2026-12-09），本機工作區基線。
- 入口 `python tests/run_person_b.py PF-01 --port 15185 --pilot`。
- 本報告記錄預跑。正式結果依計畫環境及門檻判定。
- 本機 FastAPI `-m uvicorn pf01_monitor:make_app --factory --host 127.0.0.1 --port 15185 --no-access-log`，入口 `http://127.0.0.1:15185`。
- [FastAPI 日誌](../test-runs/local-20261211-122932-faae1f/fastapi.log)
- [environment.json](../test-runs/local-20261211-122932-faae1f/environment.json)
- [http.jsonl](../test-runs/local-20261211-122932-faae1f/http.jsonl)
- [pool.jsonl](../test-runs/local-20261211-122932-faae1f/pool.jsonl)
- [reconciliation.json](../test-runs/local-20261211-122932-faae1f/reconciliation.json)
- [resources.jsonl](../test-runs/local-20261211-122932-faae1f/resources.jsonl)
- [result.json](../test-runs/local-20261211-122932-faae1f/result.json)
- [schedule.json](../test-runs/local-20261211-122932-faae1f/schedule.json)
- [throughput.json](../test-runs/local-20261211-122932-faae1f/throughput.json)

連線池初始化移到正式計時之前。短輪次以 200 筆活動、20 個已驗證會員、5 秒升載及 15 秒維持，實送 60／60 筆維持期查詢，實測 4.0 次／秒，錯誤率 0%。列表、搜尋、詳情 P95 為 0.219、0.250、0.250 秒，兩筆發布 P95 為 0.172 秒，均在 3 秒內完成。MySQL 由 200 增為 202 筆，HTTP 回應 ID 與發布者歸屬逐筆相符。保留首輪發送節奏偏離供追查。 [首輪報告](JoinPal-PF-01-local-20261211-122729-65aadc.md)

```json
{
  "case": "PF-01",
  "pilot": true,
  "workload": {
    "members": 20,
    "ramp": 5,
    "steady": 15,
    "waves": 1,
    "publishers_per_wave": 2
  },
  "clock": {
    "monotonic": 187568.484,
    "utc": "2026-12-11T04:29:57.274270+00:00",
    "start": 187571.484,
    "steady_start": 187576.484,
    "steady_end": 187591.484
  },
  "checks": {
    "seed": true,
    "pacing": true,
    "monitoring": true,
    "query_errors": true,
    "timings": true,
    "publications": true
  },
  "pacing": {
    "planned_steady_queries": 60,
    "sent_steady_queries": 60,
    "steady_query_rps": 4.0,
    "steady_failures": 0,
    "steady_error_rate": 0.0,
    "missing_or_outside_steady": 0,
    "participating_accounts": 20,
    "accounts_with_valid_http_snapshot": 20,
    "expected_queries_per_5s": 20,
    "min_queries_per_5s": 20,
    "max_queries_per_5s": 20,
    "pacing_valid": true
  },
  "planned_window_metrics": {
    "list": {
      "planned": 24,
      "sent": 24,
      "missing": 0,
      "ok": 24,
      "failed_sent": 0,
      "error_rate": 0.0,
      "within_3s": 24,
      "within_3s_rate": 1.0,
      "p95_seconds": 0.219,
      "http": {
        "200": 24
      },
      "outcomes": {
        "ok": 24
      },
      "max_dispatch_lag_seconds": 0.01600000000325963,
      "max_send_lag_seconds": 0.031000000017229468
    },
    "search": {
      "planned": 18,
      "sent": 18,
      "missing": 0,
      "ok": 18,
      "failed_sent": 0,
      "error_rate": 0.0,
      "within_3s": 18,
      "within_3s_rate": 1.0,
      "p95_seconds": 0.25,
      "http": {
        "200": 18
      },
      "outcomes": {
        "ok": 18
      },
      "max_dispatch_lag_seconds": 0.01600000000325963,
      "max_send_lag_seconds": 0.031000000017229468
    },
    "detail": {
      "planned": 18,
      "sent": 18,
      "missing": 0,
      "ok": 18,
      "failed_sent": 0,
      "error_rate": 0.0,
      "within_3s": 18,
      "within_3s_rate": 1.0,
      "p95_seconds": 0.25,
      "http": {
        "200": 18
      },
      "outcomes": {
        "ok": 18
      },
      "max_dispatch_lag_seconds": 0.01600000000325963,
      "max_send_lag_seconds": 0.01600000000325963
    },
    "publish": {
      "planned": 2,
      "sent": 2,
      "missing": 0,
      "ok": 2,
      "failed_sent": 0,
      "error_rate": 0.0,
      "within_3s": 2,
      "within_3s_rate": 1.0,
      "p95_seconds": 0.172,
      "http": {
        "201": 2
      },
      "outcomes": {
        "ok": 2
      },
      "max_dispatch_lag_seconds": 0.031000000017229468,
      "max_send_lag_seconds": 0.046999999991385266
    }
  },
  "actual_steady_query_metrics": {
    "list": {
      "planned": 24,
      "sent": 24,
      "missing": 0,
      "ok": 24,
      "failed_sent": 0,
      "error_rate": 0.0,
      "within_3s": 24,
      "within_3s_rate": 1.0,
      "p95_seconds": 0.219,
      "http": {
        "200": 24
      },
      "outcomes": {
        "ok": 24
      },
      "max_dispatch_lag_seconds": 0.01600000000325963,
      "max_send_lag_seconds": 0.031000000017229468
    },
    "search": {
      "planned": 18,
      "sent": 18,
      "missing": 0,
      "ok": 18,
      "failed_sent": 0,
      "error_rate": 0.0,
      "within_3s": 18,
      "within_3s_rate": 1.0,
      "p95_seconds": 0.25,
      "http": {
        "200": 18
      },
      "outcomes": {
        "ok": 18
      },
      "max_dispatch_lag_seconds": 0.01600000000325963,
      "max_send_lag_seconds": 0.031000000017229468
    },
    "detail": {
      "planned": 18,
      "sent": 18,
      "missing": 0,
      "ok": 18,
      "failed_sent": 0,
      "error_rate": 0.0,
      "within_3s": 18,
      "within_3s_rate": 1.0,
      "p95_seconds": 0.25,
      "http": {
        "200": 18
      },
      "outcomes": {
        "ok": 18
      },
      "max_dispatch_lag_seconds": 0.01600000000325963,
      "max_send_lag_seconds": 0.01600000000325963
    }
  },
  "monitoring": {
    "samples": 5,
    "mysql": 5,
    "docker": 5,
    "health": 5,
    "pool": 13
  },
  "publications": {
    "planned": 2,
    "stored": 2,
    "http_ok": 2,
    "matched": 2,
    "events_before": 200,
    "events_after": 202
  },
  "pass": true
}
```
