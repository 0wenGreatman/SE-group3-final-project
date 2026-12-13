# JoinPal SMK-01～03 隔離雲端部署冒煙

- 結果 PASS。測試計畫 v1.4。
- run_id cloud-smoke-20261213-122505-17eb6f。
- Asia/Taipei 2026-12-13 12:25:05 +08:00。
- Git 基線 2651684eeafd21bc53767f8811e71acae8a5af11。
- GCP project-663e79c1-6672-4984-baf / asia-east1 / joinpal-final-qa-pf-pfclose1。
- HTTPS https://joinpal-final-qa-pf-pfclose1-129840803715.asia-east1.run.app
- 修訂版 joinpal-final-qa-pf-pfclose1-00001-jpv，100% 流量。
- 映像 asia-east1-docker.pkg.dev/project-663e79c1-6672-4984-baf/joinpal/web@sha256:ab684eb10b09af70dfdec45f6e94583b21ec149e95130c7011ab0f9b1f25c7ea
- Cloud SQL project-663e79c1-6672-4984-baf:asia-east1:joinpal-final-qa-db，資料庫 joinpal_pf_pfclose1。

## 重跑與證據

- deploy/gcp/setup-acceptance.ps1 -Stage Smoke 呼叫既有 node --test tests/smoke/deployment.test.mjs。
- [去敏冒煙輸出](../test-runs/cloud-smoke-20261213-122505-17eb6f/smoke.log)
