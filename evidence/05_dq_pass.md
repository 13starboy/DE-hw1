# Evidence 05 — DQ-проверки: успешный проход

## Где реализовано

Задача data_quality_stg в dags/rick_morty_dag.py. Две проверки:

- unique(id) - в рамках пакета batch_id
- not_null(name) - в рамках пакета batch_id

## Лог успешного прохода

    Using connection ID 'postgres_default' for task execution.
    DQ OK for batch 2026-12-03: rows=826, dupes=0, nulls=0
    Done. Returned value was: 826
    Marking task as SUCCESS.

## Что доказывает

Проверки выполняются на каждом запуске DAG. При корректных данных задача завершается успешно, и пайплайн продолжается (dbt_run получает данные и строит DDS)