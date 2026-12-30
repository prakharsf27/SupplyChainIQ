# 06 — Security Audit & Production Readiness

*No actual secret values, passwords, API keys, or database connection strings appear anywhere in this document.*

---

## 1. Secret & Credential Hygiene

| Control | Status | Evidence |
| --- | --- | --- |
| `.env` files excluded from Git | **PASS** | `.gitignore` ignores `.env`, `.env.local`, `.env.*.local`, `*.pem`, `*.key`; `git ls-files` verified zero `.env` or raw CSV files tracked. |
| No hardcoded API keys or DB URLs in source | **PASS** | `config.py` defaults use safe placeholders (`change_me_local_dev_only`, `replace-with-a-secure-random-secret-min-32-chars`). Production reads `DATABASE_URL`, `JWT_SECRET_KEY`, and `GEMINI_API_KEY` from Render env vars. |
| No API key exposure to frontend bundle | **PASS** | Vite exposes only `VITE_*` variables (`VITE_API_BASE_URL`). `GEMINI_API_KEY` exists solely on Render backend; `/api/v1/health` and `/api/v1/copilot/status` expose only boolean `gemini_configured` + model name. |
| No local paths/commands in error responses | **PASS** | Fixed `backtest_service.py` so missing artifacts log server-side and return a safe generic message; `pipeline.py` returns logical DQ JSON without filesystem paths; `exceptions.py` masks unhandled 500 tracebacks. |
| Demo password caveat | **ACTION** | Local dev admin account used a user-requested demo password during Phase 5 testing. **Rotate that password in Neon immediately** if it was migrated unchanged. |

---

## 2. Authentication & Authorization Audit

- **Password hashing:** `bcrypt` with per-user random salt (`backend/app/core/security.py`).
- **JWT signing & revocation:** HS256 JWT containing `sub`, `role`, `email`, `jti`, `iat`, `exp` (`60 min` default). `POST /api/v1/auth/logout` persists `jti` in `revoked_tokens`, checked on every authenticated request (`deps.py`).
- **Least-privilege registration:** `POST /api/v1/auth/register` ignores any client-supplied `role` and always assigns `viewer` (covered by automated test).
- **Backend RBAC enforcement:** Every protected router enforces `require_roles(...)` at the FastAPI dependency layer — hiding buttons in React is purely UX convenience. All 15 tested unauthenticated endpoints on Render returned **`HTTP 401`**.
- **Privilege-escalation protections:**
  - `PATCH /api/v1/auth/users/{user_id}` blocks non-admins (`403`), self-role-change/deactivation (`403`), and demoting/deactivating the last active admin (`409`, locked with `with_for_update(of=User)`).
  - Copilot conversations strictly enforce `user_id == current.id` ownership isolation.
- **Known auth trade-offs:**
  - **JWT stored in `localStorage`:** Vulnerable to XSS if an attacker executes arbitrary JS. Acceptable for cross-origin academic Vercel ↔ Render SPA with strict React escaping and `X-Content-Type-Options: nosniff`; upgrade path is `HttpOnly; Secure; SameSite=None` cookies + CSRF token.
  - **No MFA / email verification / password-reset flow** in current scope.
  - **`revoked_tokens` cleanup:** No scheduled purge removes expired `jti` rows (negligible growth at academic scale).

---

## 3. Input Validation, Injection & Rate Limiting

- **SQL injection:** **Mitigated.** All queries use parameterized SQLAlchemy 2.x ORM/Core constructs (`select`, `where`, `bindparam`). Zero raw string-interpolated user SQL.
- **LLM prompt/SQL safety:** Gemini **never** receives database credentials or SQL execution tools — only 7 typed, allowlisted read-only Python functions (`copilot_tools.py`), bounded to `8` history messages and `12,000` context chars.
- **CORS (`backend/app/main.py`):** Configured from explicit comma-separated `CORS_ORIGINS` env var (no wildcard `*`). Allowed methods and headers are explicitly enumerated.
- **Rate limiting (`backend/app/core/rate_limit.py`):**
  - `POST /api/v1/auth/login` & `/register`: `30 req/min/IP` sliding window (in-memory, skipped when `ENVIRONMENT=test`).
  - **Gap noted:** `/api/v1/copilot/chat` and `/api/v1/forecasts/generate` do not yet have dedicated per-user rate limits (should be added if opened publicly to preserve Gemini free-tier quota).
- **Frontend security headers (`frontend/vercel.json`):** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, plus `immutable` caching for hashed assets and `must-revalidate` for `/index.html`.
- **Missing CSP header:** A strict `Content-Security-Policy` is recommended as a follow-up hardening item.

---

## 4. Logging, Monitoring & Dependency Profile

- **Structured request logging:** Every HTTP request emits method, path, status, duration (ms), and `X-Request-ID`. No passwords, tokens, or API keys are logged.
- **Slim production dependencies (`backend/requirements-prod.txt`):** Excludes training/dev-only bloat (`mlflow`, `matplotlib`, `lightgbm`, `pytest`, `ruff`). Versions are pinned (`fastapi==0.115.12`, `SQLAlchemy==2.0.40`, `PyJWT==2.10.1`, `bcrypt==4.3.0`, `xgboost==2.1.4`, `shap==0.47.1`, `google-genai==3.12.0`).
- **Dependency vulnerability note:** An automated CVE scan (`pip-audit` / `npm audit`) was **not** executed in this session — recommended before any enterprise deployment.

---

## 5. Free-Tier Cloud Deployment Constraints & Mitigations

| Risk / Limit | Platform | Mitigation Implemented | Remaining Exposure |
| --- | --- | --- | --- |
| **512 MiB RAM ceiling** | Render Free | Lazy ML imports (`ml_service.py`: `143.1 MiB` idle, `298.2 MiB` with both models loaded); single Uvicorn worker; slim `requirements-prod.txt`; `pool_size=3`. | Headroom (~210 MiB) can tighten under concurrent SHAP + PDF requests. |
| **Spin-down cold starts** | Render Free (~15 min idle) | Frontend `apiClient` `35s` timeout + 1 auto-retry on `502`/`503`/`504`/`ECONNABORTED`; friendly wake-up message. | First request after sleep takes ~20–50s. |
| **Idle TCP drop / scale-to-zero** | Neon Free (~5 min idle) | `pool_pre_ping=True`, `pool_recycle=240`, `connect_timeout=10`, bounded read-only TTL cache (`300s`). | Cold DB wake adds 1–3s on first hit. |
| **0.5 GiB storage limit** | Neon Free | Local DB size `381 MB` (fits free tier); no raw CSVs or redundant ETL copies stored. | Large `audit_logs`/`prediction_logs` growth over years would require retention cleanup. |
| **Gemini free-tier RPM/503 spikes** | Google AI Studio | Configurable `GEMINI_MODEL=gemini-3.5-flash-lite`, `30s` timeout, history/context caps, honest `503` UI fallback (no fake replies). | Transient upstream `503` high-demand errors can still occur. |
| **Stale lazy JS chunks on deploy** | Vercel | Excluded `/assets/*` & static extensions from SPA rewrite + `immutable`/`must-revalidate` headers + `ErrorBoundary` + one-shot `vite:preloadError` reload. | Requires hard reload only if a user clicks during mid-deploy asset swap. |
| **Single-process caches/limiters** | Render 1 worker | Works cleanly for 1 worker. | Must move to Redis if scaling to >1 worker. |
