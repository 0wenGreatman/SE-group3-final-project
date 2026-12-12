# JoinPal SMK-01～03 隔離雲端部署冒煙

- 結果 PASS。測試計畫 v1.4。
- run_id cloud-smoke-20261212-220800-d95840。
- Asia/Taipei 2026-12-12 22:08:00 +08:00。
- Git 基線 b023d4af66afa147587c2d4071ce590cd1ffbf17。
- GCP project-663e79c1-6672-4984-baf / asia-east1 / joinpal-final-qa-pf-stpilot。
- HTTPS https://joinpal-final-qa-pf-stpilot-129840803715.asia-east1.run.app
- 修訂版 joinpal-final-qa-pf-stpilot-00001-kld，100% 流量。
- 映像 asia-east1-docker.pkg.dev/project-663e79c1-6672-4984-baf/joinpal/web@sha256:5736c8d548a548a5eff1812d506b9301f3ec3841e5700eb1ea38ae6e0e1c27f8
- Cloud SQL project-663e79c1-6672-4984-baf:asia-east1:joinpal-final-qa-db，資料庫 joinpal_pf_stpilot。

## 重跑與證據

- deploy/gcp/setup-acceptance.ps1 -Stage Smoke 呼叫既有 node --test tests/smoke/deployment.test.mjs。
- [去敏冒煙輸出](../test-runs/cloud-smoke-20261212-220800-d95840/smoke.log)
