# SupplyChainIQ — Deployment Environment Variables

## Backend (Render Web Service)

| Variable | Required | Example / Default | Notes |
| --- | :---: | --- | --- |
| `ENVIRONMENT` | Yes | `production` | Enables production environment semantics |
| `DATABASE_URL` | Yes | `postgresql+psycopg://<user>:<pass>@<neon-host>/<db>?sslmode=require` | Neon pooled or direct SSL connection string |
| `JWT_SECRET_KEY` | Yes | *(auto-generated 32+ chars)* | Never reuse dev placeholder |
| `JWT_ALGORITHM` | No | `HS256` | Default |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | No | `60` | Token TTL |
| `CORS_ORIGINS` | Yes | `https://your-app.vercel.app` | Explicit comma-separated origins (no `*`) |
| `GEMINI_API_KEY` | Yes | *(Google AI Studio key)* | Server-side only; NEVER put in Vercel! |
| `GEMINI_MODEL` | No | `gemini-3.5-flash-lite` | Free-tier recommended Flash Lite model |
| `GEMINI_TIMEOUT_SECONDS` | No | `30` | Request timeout |
| `COPILOT_MAX_HISTORY_MESSAGES` | No | `8` | Bounds token consumption |
| `COPILOT_MAX_CONTEXT_CHARS` | No | `12000` | Bounds grounded JSON context |
| `ML_ARTIFACTS_DIR` | No | `ml/artifacts` | Relative path (no hardcoded local paths) |
| `DATA_GOLD_DIR` | No | `data/gold` | Relative path for DQ report JSON |

## Frontend (Vercel Project)

| Variable | Required | Example | Notes |
| --- | :---: | --- | --- |
| `VITE_API_BASE_URL` | Yes | `https://supplychainiq-api.onrender.com/api/v1` | Must NOT be `localhost` in production |
| `VITE_APP_NAME` | No | `SupplyChainIQ` | Display title |

> Never add `GEMINI_API_KEY`, `DATABASE_URL`, or `JWT_SECRET_KEY` to Vercel!
