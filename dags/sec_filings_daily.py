"""Daily SEC filings pipeline.

    extract_load  ->  check_source_freshness  ->  classify_8ks  ->  dbt_build

Each task shells out to a command you can also run by hand, so a failed
task can be reproduced outside Airflow with the same command.
All settings come from environment variables (see .env.example).
"""

from __future__ import annotations

import os
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag

PROJECT_DIR = os.environ.get("PROJECT_DIR", "/opt/project")
DBT = f"cd {PROJECT_DIR}/dbt && dbt"

default_args = {
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


@dag(
    dag_id="sec_filings_daily",
    # 06:00 New York time: after EDGAR has published the previous day's filings.
    schedule="0 6 * * *",
    start_date=pendulum.datetime(2026, 11, 1, tz="America/New_York"),
    catchup=False,  # the loader's watermark handles gaps, so no need to replay missed days
    max_active_runs=1,  # two runs at once would load the same filings twice
    default_args=default_args,
    tags=["sec", "dbt"],
    doc_md=__doc__,
)
def sec_filings_daily():
    extract_load = BashOperator(
        task_id="extract_load",
        bash_command=f"cd {PROJECT_DIR} && python -m sec_pipeline extract-load --run-id '{{{{ run_id }}}}'",
    )

    # Fails the run if raw data is stale, before we build anything on top of it.
    check_source_freshness = BashOperator(
        task_id="check_source_freshness",
        bash_command=f"{DBT} source freshness --profiles-dir .",
    )

    classify_8ks = BashOperator(
        task_id="classify_8ks",
        bash_command=f"cd {PROJECT_DIR} && python -m sec_pipeline classify --run-id '{{{{ run_id }}}}'",
    )

    # `dbt build` runs seeds, models and tests in dependency order;
    # a failing test stops the models downstream of it.
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT} build --profiles-dir .",
    )

    extract_load >> check_source_freshness >> classify_8ks >> dbt_build


sec_filings_daily()
