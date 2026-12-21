# SupplyChainIQ — Authentication & RBAC

## Authentication Mechanism

- **Password hashing:** `bcrypt` with per-user random salt (`app/core/security.py`).
- **JWT tokens:** HS256 signed with `JWT_SECRET_KEY`, carrying `sub` (user UUID), `email`, `role`, `jti`, `iat`, and `exp`.
- **Logout / Revocation:** `POST /api/v1/auth/logout` inserts the token `jti` into PostgreSQL `revoked_tokens`; `get_current_user` checks revocation on every authenticated request.
- **Rate Limiting:** Sliding-window limiter (`AUTH_RATE_LIMIT_PER_MINUTE=30`) guards `/auth/register` and `/auth/login`.
- **Self-Registration Safety:** `POST /api/v1/auth/register` always assigns the least-privilege `viewer` role.

## Role Aliases & Permission Matrix

Canonical roles: `admin`, `analyst`, `viewer`. Legacy Phase 2 role names normalize cleanly (`administrator → admin`, `operations_manager → analyst`, `business_analyst → viewer`).

| Capability | `admin` | `analyst` | `viewer` |
| --- | :---: | :---: | :---: |
| Executive Dashboard & Analytics | Yes | Yes | Yes |
| Shipment & Seller Intelligence | Yes | Yes | Yes |
| View Forecast / Prediction / Report History | Yes | Yes | Yes |
| Generate Forecasts & Delivery Predictions | Yes | Yes | **403** |
| Run & Save Inventory Simulations | Yes | Yes | **403** |
| Generate CSV/PDF Reports | Yes | Yes | **403** |
| Manage Users & Roles (`/auth/users`) | Yes | **403** | **403** |
| Pipeline Monitoring & Model Metrics | Yes | **403** | **403** |

## Secure Local Admin Bootstrap

No admin password is hardcoded anywhere. Bootstrap locally via environment variables:

```bash
BOOTSTRAP_ADMIN_EMAIL=admin@example.com \
BOOTSTRAP_ADMIN_PASSWORD='<strong-password-min-10-chars>' \
BOOTSTRAP_ADMIN_NAME='System Admin' \
backend/.venv/bin/python scripts/bootstrap_admin.py
```
