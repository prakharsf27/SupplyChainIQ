# Neon PostgreSQL Migration Guide

## Local Database Size Assessment (Actual Measured)

- **Current local DB size:** **`380.71 MiB` (`381 MB`)** — **74.4%** of Neon Free Tier's `0.5 GiB` (`512 MiB`) limit.
- **Top tables (data + indexes):**
  - `shipment_analytics`: `84 MB` (`46 MB` indexes, `99,252` rows)
  - `order_items`: `56 MB` (`20 MB` indexes, `112,413` rows)
  - `orders`: `54 MB` (`26 MB` indexes, `99,252` rows)
  - `order_reviews`: `53 MB` (`25 MB` indexes, `99,036` rows)
  - `customers`: `50 MB` (`28 MB` indexes, `99,441` rows)
  - `order_payments`: `31 MB` (`13 MB` indexes, `103,692` rows)
  - `seller_performance_daily`: `29 MB` (`13 MB` indexes, `69,273` rows)
  - `products`: `12 MB` (`3.9 MB` indexes, `32,951` rows)
- **Important finding:** The Phase 2 Run 2 idempotency UPSERT created dead tuples/index bloat locally. A clean dump + restore into Neon (after running `VACUUM FULL` or simply via `pg_dump`/`pg_restore`) produces a compact database well below Neon's `512 MiB` free ceiling.

## Safe Migration Procedure (Run Manually When Ready)

*(Never connects to or uploads data automatically.)*

1. Create a free project in [Neon](https://neon.tech/) (region closest to Render backend).
2. Copy the Neon connection string (`postgresql://...?sslmode=require`).
3. **Initialize schema via Alembic (optional double-check on empty DB):**
   ```bash
   DATABASE_URL="postgresql+psycopg://<neon-user>:<neon-pass>@<neon-host>/<db>?sslmode=require" \
     backend/.venv/bin/alembic -c backend/alembic.ini upgrade head
   ```
4. **Export local PostgreSQL (preserves local data untouched):**
   ```bash
   pg_dump -U supplychainiq -d supplychainiq --format=custom --no-owner --no-acl -f /tmp/supplychainiq_dump.dump
   ```
5. **Restore into Neon:**
   ```bash
   pg_restore --no-owner --no-acl --clean --if-exists \
     -d "postgresql://<neon-user>:<neon-pass>@<neon-host>/<db>?sslmode=require" \
     /tmp/supplychainiq_dump.dump
   ```
6. **Verify row counts match local:**
   Compare `customers` (`99,441`), `orders` (`99,252`), `order_items` (`112,413`), `shipment_analytics` (`99,252`), `seller_performance_daily` (`69,273`), `weekly_category_demand` (`4,482`), and check `pg_database_size` in Neon is `< 450 MiB`.
7. Remove `/tmp/supplychainiq_dump.dump` when finished.
