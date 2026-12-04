# Evidence 01 — Первый успешный запуск DAG (batch_id = 2026-12-03)

## Команда запуска

    docker compose exec airflow-scheduler airflow dags trigger \
      -e 2026-12-03T00:00:00+00:00 \
      rick_morty_pipeline

## Статус запуска

    dag_id              | run_id                            | state
    rick_morty_pipeline | manual__2026-12-03T00:00:00+00:00 | success

Все три задачи успешны: extract_and_load_stg, data_quality_stg, dbt_run.

## Логи ключевых задач

### extract_and_load_stg

    Extracted 826 characters from API
    Transformed 826 rows
    Appended 826 rows to stg.characters_raw (batch_id=2026-12-03)
    batch_id=2026-12-03, rows=826

### data_quality_stg

    Using connection ID 'postgres_default' for task execution.
    DQ OK for batch 2026-12-03: rows=826, dupes=0, nulls=0

### dbt_run

    1 of 1 START sql incremental model dds.dim_characters .......................... [RUN]
    1 of 1 OK created sql incremental model dds.dim_characters ..................... [CREATE TABLE in 0.30s]
    Finished running 1 incremental model
    Completed successfully

## Проверка результата

    SELECT 'stg total' AS what, COUNT(*) FROM stg.characters_raw
    UNION ALL
    SELECT 'stg batch 2026-12-03', COUNT(*) FROM stg.characters_raw WHERE batch_id='2026-12-03'
    UNION ALL
    SELECT 'dds current', COUNT(*) FROM dds.dim_characters WHERE is_current = TRUE
    UNION ALL
    SELECT 'dds total versions', COUNT(*) FROM dds.dim_characters;

| what | count |
|---|---:|
| stg total | 826 |
| stg batch 2026-12-03 | 826 |
| dds current | 826 |
| dds total versions | 826 |

Проверка уникальности актуальной версии:

    SELECT COUNT(*) AS characters_with_multiple_current
    FROM (
        SELECT character_id FROM dds.dim_characters
        WHERE is_current = TRUE
        GROUP BY character_id HAVING COUNT(*) > 1
    ) t;

Результат: 0