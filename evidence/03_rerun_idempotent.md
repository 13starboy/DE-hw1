# Evidence 03 — Повторный запуск (batch_id = 2026-12-03): идемпотентность

## Выполняем повтор

    docker compose exec airflow-scheduler airflow tasks clear \
      rick_morty_pipeline \
      --start-date 2026-12-03T00:00:00 \
      --end-date 2026-12-03T23:59:59 \
      --yes

Это перезапустит все три задачи для запуска
manual__2026-12-03T00:00:00+00:00 с тем же batch_id = 2026-12-03

## Проверка после повтора

    SELECT 'stg total' AS what, COUNT(*) FROM stg.characters_raw
    UNION ALL
    SELECT 'stg batch 2026-12-03', COUNT(*) FROM stg.characters_raw WHERE batch_id='2026-12-03'
    UNION ALL
    SELECT 'dds current', COUNT(*) FROM dds.dim_characters WHERE is_current = TRUE
    UNION ALL
    SELECT 'dds total versions', COUNT(*) FROM dds.dim_characters;

| what | count |
|---|---:|
| stg total | 1652 |
| stg batch 2026-12-03 | 826 |
| dds current | 826 |
| dds total versions | 826 |

stg total не вырос до 2478, потому что пакет перезаписывается без накопления дублей

## Что это доказывает?

- Повторный запуск не создаёт лишних записей ни в STG, ни в DDS
- batch_id это ключ идемпотентности на уровне пакета