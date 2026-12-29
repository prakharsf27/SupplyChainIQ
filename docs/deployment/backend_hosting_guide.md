# Backend Hosting Setup Guide (Render Free Tier)

> Configuration file ready: [`render.yaml`](../../render.yaml) (no resources created automatically).

## Important Prerequisite: Serving Artifacts (`1.23 MiB`)
`ml/artifacts/` is gitignored by default. Before deploying to Render, ensure `ml/artifacts/delivery/` (`369.8 KiB`) and `ml/artifacts/demand/` (`891.1 KiB`) plus `data/gold/data_quality_report.json` are available in the deployed environment (either via a private deployment branch or a build-step download from GitHub Releases).

## Steps
1. Sign in to [Render](https://render.com/) → **New → Web Service** (or **Blueprint** using `render.yaml`).
2. Select **Free** plan (`512 MiB` RAM, single worker `--workers 1`).
3. Build command:
   ```bash
   pip install -r backend/requirements-prod.txt
   ```
   *(Excludes `mlflow`, `matplotlib`, `lightgbm`, `pytest`, and `ruff` to keep install fast and RAM lean.)*
4. Start command:
   ```bash
   uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT --workers 1
   ```
5. Health check path: `/api/v1/health/live`
6. Set required env vars (`DATABASE_URL`, `JWT_SECRET_KEY`, `CORS_ORIGINS`, `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`).
7. Verify `/api/v1/health` returns `{"status": "healthy", "database": {"status": "connected"}}`.
