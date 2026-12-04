# Evidence 06 — DQ-проверки: обнаружение нарушения

## Симуляция нарушения

    UPDATE stg.characters_raw
    SET name = NULL
    WHERE batch_id = '2026-12-03' AND id = 1;

Затем перезапускаем только data_quality_stg:

    docker compose exec airflow-scheduler airflow tasks clear \
      rick_morty_pipeline \
      --start-date 2026-12-03T00:00:00 \
      --end-date 2026-12-03T23:59:59 \
      --task-regex '^data_quality_stg$' \
      --yes

## Статус задач после перезапуска

    task_id              | state
    data_quality_stg     | failed
    dbt_run              | upstream_failed
    extract_and_load_stg | success

## Лог падения

    ERROR - Task failed with exception
    Traceback (most recent call last):
      ...
      File "/opt/airflow/dags/rick_morty_dag.py", line 76, in data_quality_stg
        raise AirflowFailException(
    airflow.exceptions.AirflowFailException: DQ not_null(name) failed for batch 2026-12-03: 1 nulls
    Immediate failure requested. Marking task as FAILED.
    Task exited with return code 1

## Восстановление

    UPDATE stg.characters_raw
    SET name = 'Rick Sanchez'
    WHERE batch_id = '2026-12-03' AND id = 1;

После восстановления, перезапустил data_quality_stg и она прошла успешно

## Что доказывает

- Критическая ошибка валит задачу
- dbt_run не запускается, значит плохие данные не попадут в DDS