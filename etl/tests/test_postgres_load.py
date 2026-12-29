import sys
from pathlib import Path

import pytest
from sqlalchemy import func, select

PROJECT_ROOT = Path(__file__).resolve().parents[2]
for p in (PROJECT_ROOT, PROJECT_ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from etl.scripts.load_postgres import seed_default_roles, upsert_table  # noqa: E402

from app.db.session import check_database_health, get_engine  # noqa: E402
from app.models import Role, Seller  # noqa: E402


def test_postgres_upsert_is_idempotent() -> None:
    status, _, _ = check_database_health()
    if status != "connected":
        pytest.skip("PostgreSQL not available")

    import pandas as pd

    engine = get_engine()
    seed_default_roles(engine)
    with engine.connect() as conn:
        count_first = conn.execute(select(func.count()).select_from(Role)).scalar_one()
        role_names = {r[0] for r in conn.execute(select(Role.name)).fetchall()}
    seed_default_roles(engine)
    with engine.connect() as conn:
        count_second = conn.execute(select(func.count()).select_from(Role)).scalar_one()
    assert count_second == count_first
    assert {"administrator", "operations_manager", "business_analyst"}.issubset(role_names)

    # Test idempotent UPSERT with a synthetic row then delete it cleanly.
    test_id = "__etl_pytest_seller__"
    df = pd.DataFrame(
        [
            {
                "seller_id": test_id,
                "zip_code_prefix": "01001",
                "city": "sao paulo",
                "state": "SP",
            }
        ]
    )
    try:
        upsert_table(engine, Seller.__table__, ["seller_id"], df)
        upsert_table(engine, Seller.__table__, ["seller_id"], df)
        with engine.connect() as conn:
            found = conn.execute(
                select(func.count()).select_from(Seller).where(Seller.seller_id == test_id)
            ).scalar_one()
        assert found == 1
    finally:
        with engine.begin() as conn:
            conn.execute(Seller.__table__.delete().where(Seller.seller_id == test_id))
