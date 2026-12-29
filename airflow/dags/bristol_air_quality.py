"""Collect the latest readings every hour, then rebuild and test the models."""

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

with DAG(
    dag_id="bristol_air_quality",
    description=__doc__,
    schedule="20 * * * *",  # 20 minutes past, to give the council time to publish the hour
    start_date=datetime(2026, 1, 1),
    catchup=False,  # the API only serves the latest hour, so there is no past to catch up on
    max_active_runs=1,
    default_args={
        "retries": 3,
        "retry_delay": timedelta(minutes=2),
        "retry_exponential_backoff": True,
        "execution_timeout": timedelta(minutes=10),
    },
    tags=["air-quality"],
) as dag:
    load_live = BashOperator(task_id="load_live_readings", bash_command="bristol-air load-live")
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="dbt build --project-dir $DBT_PROJECT_DIR --profiles-dir $DBT_PROJECT_DIR",
    )

    load_live >> dbt_build
