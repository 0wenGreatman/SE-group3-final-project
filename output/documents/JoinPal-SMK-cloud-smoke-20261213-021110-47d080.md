# JoinPal SMK-01～03 隔離雲端部署冒煙

- 結果 PASS。測試計畫 v1.4。
- run_id cloud-smoke-20261213-021110-47d080。
- Asia/Taipei 2026-12-13 02:11:10 +08:00。
- Git 基線 fb9465147a2e9c7c76484b86cbdbd870b7b07e35。
- GCP project-663e79c1-6672-4984-baf / asia-east1 / joinpal-final-qa-pf-pfopt4。
- HTTPS https://joinpal-final-qa-pf-pfopt4-129840803715.asia-east1.run.app
- 修訂版 joinpal-final-qa-pf-pfopt4-00001-sth，100% 流量。
- 映像 asia-east1-docker.pkg.dev/project-663e79c1-6672-4984-baf/joinpal/web@sha256:2c9b9c4c2761af3f38b2adadc06115f625800ba624d81ac572b9acdb64ac66e1
- Cloud SQL project-663e79c1-6672-4984-baf:asia-east1:joinpal-final-qa-db，資料庫 joinpal_pf_pfopt4。

## 重跑與證據

- deploy/gcp/setup-acceptance.ps1 -Stage Smoke 呼叫既有 node --test tests/smoke/deployment.test.mjs。
- [去敏冒煙輸出](../test-runs/cloud-smoke-20261213-021110-47d080/smoke.log)
