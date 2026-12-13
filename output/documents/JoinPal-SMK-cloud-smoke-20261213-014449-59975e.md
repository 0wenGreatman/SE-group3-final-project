# JoinPal SMK-01～03 隔離雲端部署冒煙

- 結果 PASS。測試計畫 v1.4。
- run_id cloud-smoke-20261213-014449-59975e。
- Asia/Taipei 2026-12-13 01:44:49 +08:00。
- Git 基線 a83db3891b2a169e3766dbb41557636540b2cfed。
- GCP project-663e79c1-6672-4984-baf / asia-east1 / joinpal-final-qa-pf-stopt0。
- HTTPS https://joinpal-final-qa-pf-stopt0-129840803715.asia-east1.run.app
- 修訂版 joinpal-final-qa-pf-stopt0-00001-sxm，100% 流量。
- 映像 asia-east1-docker.pkg.dev/project-663e79c1-6672-4984-baf/joinpal/web@sha256:feb5379949913607098f457a7b6dd2dbe4412dd49d3841e7b3e728232d7590c9
- Cloud SQL project-663e79c1-6672-4984-baf:asia-east1:joinpal-final-qa-db，資料庫 joinpal_pf_stopt0。

## 重跑與證據

- deploy/gcp/setup-acceptance.ps1 -Stage Smoke 呼叫既有 node --test tests/smoke/deployment.test.mjs。
- [去敏冒煙輸出](../test-runs/cloud-smoke-20261213-014449-59975e/smoke.log)
