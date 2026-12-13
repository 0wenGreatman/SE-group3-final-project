# JoinPal SMK-01～03 隔離雲端部署冒煙

- 結果 PASS。測試計畫 v1.4。
- run_id cloud-smoke-20261213-023558-1249fa。
- Asia/Taipei 2026-12-13 02:35:58 +08:00。
- Git 基線 8dfd6fbe9172dce27dbd3127decfe522e4a2c120。
- GCP project-663e79c1-6672-4984-baf / asia-east1 / joinpal-final-qa-pf-pfopt5。
- HTTPS https://joinpal-final-qa-pf-pfopt5-129840803715.asia-east1.run.app
- 修訂版 joinpal-final-qa-pf-pfopt5-00001-v8x，100% 流量。
- 映像 asia-east1-docker.pkg.dev/project-663e79c1-6672-4984-baf/joinpal/web@sha256:0469949936064e2a20a85f5cfc6bd74a1f0860da65f0fb7c895e6358191c6ed7
- Cloud SQL project-663e79c1-6672-4984-baf:asia-east1:joinpal-final-qa-db，資料庫 joinpal_pf_pfopt5。

## 重跑與證據

- deploy/gcp/setup-acceptance.ps1 -Stage Smoke 呼叫既有 node --test tests/smoke/deployment.test.mjs。
- [去敏冒煙輸出](../test-runs/cloud-smoke-20261213-023558-1249fa/smoke.log)
