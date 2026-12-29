# SupplyChainIQ — Zero-Cost Deployment Architecture

```mermaid
flowchart LR
    U["Browser / Evaluators"]
    V["Vercel Hobby (Free)<br/>React 18 + Vite SPA<br/>(frontend/vercel.json)"]
    R["Render Free Web Service<br/>FastAPI + Uvicorn (1 worker)<br/>XGBoost v1 + SHAP (lazy-loaded)<br/>512 MiB RAM / spins down when idle"]
    N[("Neon Free PostgreSQL<br/>0.5 GiB limit<br/>(migrated via pg_dump/pg_restore)")]
    G["Google Gemini API (Free Tier)<br/>gemini-3.5-flash-lite<br/>(server-side key only)"]

    U -->|"HTTPS"| V
    V -->|"VITE_API_BASE_URL"| R
    R -->|"DATABASE_URL (SSL)"| N
    R -->|"GEMINI_API_KEY"| G
```

## Components & Cost

| Tier | Platform | Tier / Limit | Est. Cost |
| --- | --- | --- | --- |
| Frontend | Vercel | Hobby (100 GB bandwidth/mo) | **$0** |
| Backend API + ML | Render | Free Web Service (512 MiB RAM, 0.1 CPU, sleep after 15m idle) | **$0** |
| Database | Neon | Free PostgreSQL (0.5 GiB storage, 190 compute hrs/mo) | **$0** |
| Generative AI | Google AI Studio | Gemini Free Tier (`gemini-3.5-flash-lite`, RPM/RPD caps) | **$0** |
| ETL | Local CLI | Manual run (`etl/scripts/run_pipeline.py`) | **$0** |
| CI/CD | GitHub Actions | Free public/private repo minutes | **$0** |

> Zero AWS resources and zero paid billing are required.
