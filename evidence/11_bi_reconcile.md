# ДЗ3 — Сверка показателя BI с SQL

Показатель дашборда "Всего персонажей" (KPI) сверяется с SQL-запросом к витрине при одинаковых фильтрах

```bash
python scripts/reconcile_bi_sql.py
```
```
[reconcile total] BI=826 SQL=826 -> PASS
[reconcile Dead] BI=287 SQL=287 -> PASS
[reconcile Alive] BI=439 SQL=439 -> PASS
RESULT: ALL PASS
```

Эквивалентный SQL:

```sql
-- без фильтра
SELECT SUM(total_characters) FROM dm.characters_stats;            -- 826
-- фильтр Статус = Dead
SELECT SUM(total_characters) FROM dm.characters_stats
WHERE status_bucket = 'Dead';                                     -- 287
-- фильтр Статус = Alive
SELECT SUM(total_characters) FROM dm.characters_stats
WHERE status_bucket = 'Alive';                                    -- 439
```

Значения BI сняты со скриншота дашборда (`evidence/superset_base.png`, `evidence/superset_filtered_dead.png`) и совпадают с SQL