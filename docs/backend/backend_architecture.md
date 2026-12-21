# SupplyChainIQ — Backend Architecture (Phase 4)

## Layered Structure

```text
backend/app/
├── main.py              # FastAPI app factory, CORS, X-Request-ID middleware, exception handlers
├── core/
│   ├── config.py        # Pydantic Settings (env-driven DB, JWT, ML paths, CORS, Bedrock)
│   ├── security.py      # bcrypt password hashing, JWT HS256 w/ jti, canonical role aliases
│   ├── deps.py          # Bearer JWT verification, revocation check, RBAC dependencies
│   ├── rate_limit.py    # Sliding-window in-memory rate limiter for auth endpoints
│   ├── logging.py       # Structured JSON logging
│   └── exceptions.py    # Consistent error envelope for HTTP, validation, and 500 errors
├── db/                  # Synchronous SQLAlchemy 2.x engine, Base, session dependency
├── models/              # ORM models: auth, commerce, analytics, pipeline, ml, operations
├── schemas/             # Pydantic v2 DTOs (strict extra="forbid" on ML inputs)
├── services/            # analytics, ml_service (lazy cached), inventory, report, copilot, audit
└── api/v1/              # 12 modular FastAPI routers (45 routes total)
```

## Key Architectural Guarantees

- **Synchronous SQLAlchemy 2.x** used consistently with the existing Phase 1/2 engine configuration.
- **No retraining in API requests:** `ml_service.py` lazy-loads and caches `DeliveryDelayPredictor` and `DemandForecaster` from `ml/artifacts/`.
- **Strict security boundaries:** bcrypt hashing, server-side `jti` token revocation on logout, API-level RBAC enforcement, explicit CORS origins, parameterized ORM queries only, zero hardcoded credentials, and zero exposed absolute server paths.
- **Preserved Phase 1/2/3 contracts:** `/api/v1/health*` untouched; Phase 2 Gold datasets and PostgreSQL ETL rows untouched; Phase 3 XGBoost champion models untouched.
