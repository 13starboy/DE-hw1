# ДЗ3 — Витрина dm

## Построение

```bash
cd /Users/a.m.makarenkov/artmmk/hse/de/DE-hw1
docker compose run --rm tools dbt build --full-refresh
```

```
1 of 3 OK created sql incremental model dds.dim_characters ...................... [SELECT 826]
3 of 3 OK created sql incremental model dm.character_detail ..................... [SELECT 826]
10 of 16 OK created sql incremental model dm.characters_stats ................... [SELECT 9]
PASS=16 WARN=0 ERROR=0 SKIP=0 TOTAL=16
```

Все 13 `data_tests` (unique/not_null/accepted_values из schema.yml) и 4 кастомных теста (dbt/tests/*.sql) проходят

## Строки витрины

```sql
SELECT * FROM dm.character_detail ORDER BY character_id LIMIT 3;
```
| character_id | name | status | status_bucket | species | gender | origin_name | origin_type | is_earth_origin | is_human |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Rick Sanchez | Alive | Alive | Human | Male | Earth (C-137) | Earth | t | t |
| 2 | Morty Smith | Alive | Alive | Human | Male | unknown | unknown | f | t |
| 3 | Summer Smith | Alive | Alive | Human | Female | Earth (Replacement Dimension) | Earth | t | t |

```sql
SELECT * FROM dm.characters_stats ORDER BY status_bucket, origin_type;
```
| status_bucket | origin_type | total_characters | alive_characters | dead_characters |
|---|---|---|---|---|
| Alive | Earth | 148 | 148 | 0 |
| Alive | Other | 151 | 151 | 0 |
| Alive | unknown | 140 | 140 | 0 |
| Dead | Earth | 78 | 0 | 78 |
| Dead | Other | 96 | 0 | 96 |
| Dead | unknown | 113 | 0 | 113 |
| unknown | Earth | 18 | 0 | 0 |
| unknown | Other | 35 | 0 | 0 |
| unknown | unknown | 47 | 0 | 0 |

```sql
SELECT SUM(total_characters) AS total, SUM(alive_characters) AS alive, SUM(dead_characters) AS dead FROM dm.characters_stats;
```
| total | alive | dead |
|---|---|---|
| 826 | 439 | 287 |

## Физическая реализация

- `dm.character_detail` — **incremental table**, гранулярность "текущая версия персонажа", ключ `character_id`. Индекс `idx_dm_char_species (species)`
- `dm.characters_stats` — **incremental table**, гранулярность "статус × происхождение", ключ `(status_bucket, origin_type)`. Это BI-витрина, на ней строится дашборд
- Обновление — инкрементальное (см. evidence/09_incremental.md): изменённая деталь обновляет только затронутые группы, так же повтор не искажает итог