"""The DAG file imports cleanly and has the expected shape. Skipped when Airflow is not installed."""

from pathlib import Path

import pytest

pytest.importorskip("airflow.models")
from airflow.models import DagBag  # noqa: E402

DAGS = Path(__file__).parent.parent / "dags"


def test_dag_loads_without_errors():
    bag = DagBag(dag_folder=str(DAGS), include_examples=False)
    assert bag.import_errors == {}
    dag = bag.dags["sec_filings_daily"]
    chain = ["extract_load", "check_source_freshness", "classify_8ks", "dbt_build"]
    assert set(dag.task_ids) == set(chain)
    for upstream, downstream in zip(chain[:-1], chain[1:], strict=True):
        assert dag.get_task(downstream).upstream_task_ids == {upstream}
