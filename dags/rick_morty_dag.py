from datetime import datetime, timedelta

from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.exceptions import AirflowFailException

import sys
sys.path.append("/opt/airflow/src")
from extractor import fetch_characters, transform_to_rows, load_to_stg


DEFAULT_ARGS = {
    "owner": "user",
    "retries": 2,
    "retry_delay": timedelta(minutes=1),
}


@dag(
    dag_id="rick_morty_pipeline",
    description="Rick and Morty API -> STG -> DQ -> DDS (SCD2)",
    start_date=datetime(2026, 1, 1),
    schedule_interval=None,
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["hw2", "rick_morty"],
)
def rick_morty_pipeline():

    @task
    def extract_and_load_stg(**context):
        batch_id = context["ds"]
        chars = fetch_characters()
        rows = transform_to_rows(chars)

        hook = PostgresHook(postgres_conn_id="postgres_default")
        conn = hook.get_conn()
        try:
            with conn.cursor() as cur:
                load_to_stg(cur, rows, batch_id)
            conn.commit()
        finally:
            conn.close()

        print(f"batch_id={batch_id}, rows={len(rows)}")
        return {"batch_id": batch_id, "rows": len(rows)}

    @task
    def data_quality_stg(**context):
        batch_id = context["ds"]
        hook = PostgresHook(postgres_conn_id="postgres_default")
        conn = hook.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT COUNT(*) FROM (
                        SELECT id FROM stg.characters_raw
                        WHERE batch_id = %s
                        GROUP BY id HAVING COUNT(*) > 1
                    ) t;
                """, (batch_id,))
                dupes = cur.fetchone()[0]
                if dupes > 0:
                    raise AirflowFailException(
                        f"DQ unique(id) failed for batch {batch_id}: {dupes} duplicates"
                    )

                cur.execute("""
                    SELECT COUNT(*) FROM stg.characters_raw
                    WHERE batch_id = %s
                      AND (name IS NULL OR TRIM(name) = '');
                """, (batch_id,))
                nulls = cur.fetchone()[0]
                if nulls > 0:
                    raise AirflowFailException(
                        f"DQ not_null(name) failed for batch {batch_id}: {nulls} nulls"
                    )

                cur.execute(
                    "SELECT COUNT(*) FROM stg.characters_raw WHERE batch_id = %s;",
                    (batch_id,),
                )
                total = cur.fetchone()[0]
        finally:
            conn.close()

        print(f"DQ OK for batch {batch_id}: rows={total}, dupes=0, nulls=0")
        return total

    dbt_run = BashOperator(
        task_id="dbt_run",
        bash_command=(
            "cd /opt/airflow/dbt && "
            "dbt run --profiles-dir /opt/airflow/dbt"
        ),
    )

    extract_and_load_stg() >> data_quality_stg() >> dbt_run


rick_morty_pipeline()
