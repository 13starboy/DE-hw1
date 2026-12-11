# ДЗ3 — Автоматические проверки

## Структура и содержание (независимый SQL)

```bash
python scripts/run_checks.py
```
```
[CHECK 1 structure detail] rows=826 missing_required=0 dup_keys=0 -> PASS
[CHECK 2 structure stats] rows=9 dup_keys=0 -> PASS
[CHECK 3 content alive] mart_alive=439 dds_alive=439 -> PASS
[CHECK 4 content total] mart_total=826 dds_total=826 -> PASS
RESULT: ALL PASS
```

## dbt-тесты (schema.yml data_tests + кастомные)

`dbt/models/schema.yml`:
- `character_id` — unique, not_null
- `status_bucket` — not_null, accepted_values [Alive, Dead, unknown]
- `origin_type` — not_null, accepted_values [Earth, Other, unknown]
- `characters_stats.status_bucket/origin_type/total_characters` — not_null

`dbt/tests/`:
- `unique_stats_key.sql` — дубли составного ключа
- `nonnegative_metrics.sql` — метрики ≥ 0
- `reconcile_characters.sql` — независимая сверка витрины с DDS
- `fresh_load.sql` — свежесть загрузки

```bash
docker compose run --rm tools dbt test
```
```
PASS=13 WARN=0 ERROR=0 SKIP=0 TOTAL=13
```