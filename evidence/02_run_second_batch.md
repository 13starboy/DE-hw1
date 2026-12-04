# Evidence 02 — Второй пакет (batch_id = 2026-12-04): инкрементность

## Команда запуска

    docker compose exec airflow-scheduler airflow dags trigger \
      -e 2026-12-04T00:00:00+00:00 \
      rick_morty_pipeline

## Статус запуска

    dag_id              | run_id                            | state
    rick_morty_pipeline | manual__2026-12-04T00:00:00+00:00 | success

## Идея

Данные из API не изменились. Задача extract_and_load_stg добавила новый пакет
в STG (batch_id = 2026-12-04), но dbt_run не создал новых версий в DDS,
потому что row_hash совпал с уже существующими версиями. Как итог получаем, что STG накапливает пакеты, а DDS не раздувается

## Проверка результата

    SELECT 'stg total' AS what, COUNT(*) FROM stg.characters_raw
    UNION ALL
    SELECT 'stg batch 2026-12-03', COUNT(*) FROM stg.characters_raw WHERE batch_id='2026-12-03'
    UNION ALL
    SELECT 'stg batch 2026-12-04', COUNT(*) FROM stg.characters_raw WHERE batch_id='2026-12-04'
    UNION ALL
    SELECT 'dds current', COUNT(*) FROM dds.dim_characters WHERE is_current = TRUE
    UNION ALL
    SELECT 'dds total versions', COUNT(*) FROM dds.dim_characters;

| what | count |
|---|---:|
| stg total | 1652 |
| stg batch 2026-12-03 | 826 |
| stg batch 2026-12-04 | 826 |
| dds current | 826 |
| dds total versions | 826 |

Ключевое: dds total versions = 826, а не 1652
Второй пакет не создал новых версий в DDS