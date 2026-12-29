# Deployment Checklist, Rollback & Resource Limits

## Pre-Deployment Checklist
- [ ] Confirm `git status` shows no `.env`, `backend/.env`, `data/raw/*`, or credentials staged.
- [ ] Rotate the demo password (`admin@12345`) for `admin@example.com` after migrating to Neon.
- [ ] Make the `1.23 MiB` `ml/artifacts/{delivery,demand}/` files + `data_quality_report.json` accessible to Render.
- [ ] Set `CORS_ORIGINS` explicitly to the production Vercel URL.
- [ ] Generate a strong 32+ character `JWT_SECRET_KEY`.
- [ ] Verify `/api/v1/health`, `/login`, Overview KPIs, Demand Forecast, Delivery Risk + SHAP, Reports, and Gemini Copilot end-to-end.

## Rollback Instructions
- **Frontend (Vercel):** Open **Deployments** → pick previous healthy build → **Promote to Production** (instant rollback).
- **Backend (Render):** Open **Deploys** → click **Rollback** on previous working commit, or revert commit in Git.
- **Database (Neon):** Use Neon **Point-in-Time Restore / Branching** to roll back to a pre-migration state without touching your local PostgreSQL database.

## Measured Resource Requirements & Free-Tier Limitations

| Metric | Measured Value | Free-Tier Ceiling | Status |
| --- | --- | --- | --- |
| FastAPI Idle Boot RSS (lazy ML) | **`143.1 MiB`** (`1,654 ms`) | `512 MiB` (Render Free) | Comfortable |
| After Demand Forecast Load | **`143.1 MiB`** (`4.14 ms` query) | `512 MiB` | Comfortable |
| After Delivery XGBoost + SHAP Load | **`298.2 MiB`** (`6.21 ms` warm) | `512 MiB` | **Fits** (`~214 MiB` headroom) |
| Peak RSS during large batch/Parquet read | `411.1 MiB` | `512 MiB` | Tight — keep `--workers 1` |
| ML Artifacts Total | **`1.23 MiB`** (`0.36` + `0.87 MiB`) | Easily fits | OK |
| PostgreSQL Local DB (incl. dead tuples) | **`380.71 MiB`** | `512 MiB` (Neon Free) | **Fits** (smaller after clean dump/restore) |

### Known Free-Tier Limitations
- Render Free spins down after ~15 minutes of inactivity (first request takes ~30–60s cold start).
- Single worker only (`--workers 1`) to stay safely within `512 MiB` RAM.
- Neon Free pauses compute after inactivity and enforces `0.5 GiB` storage.
- Gemini Free Tier applies RPM/RPD rate limits (`HTTP 429` handled gracefully in UI with Retry).
- In-memory auth rate limiter resets on container restart.
