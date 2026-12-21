import ast
from pathlib import Path

DAG_PATH = Path(__file__).resolve().parents[1] / "dags" / "supplychainiq_etl_dag.py"


def test_airflow_dag_syntax_and_tasks() -> None:
    source = DAG_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(DAG_PATH))
    assert tree is not None

    expected_tasks = [
        "verify_raw_sources",
        "bronze_ingest",
        "silver_transform",
        "gold_transform",
        "data_quality_checks",
        "load_postgres",
    ]
    for task_id in expected_tasks:
        assert f'task_id="{task_id}"' in source
    assert 'dag_id="supplychainiq_olist_etl"' in source
    assert '"retries": 2' in source
    assert "catchup=False" in source
