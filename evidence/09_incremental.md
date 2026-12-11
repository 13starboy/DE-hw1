# ДЗ3 — Инкрементальное обновление и идемпотентность

## Идемпотентный повтор (тот же вход)

```bash
docker compose run --rm tools dbt run
```
```
2 of 3 OK created sql incremental model dm.character_detail .................... [INSERT 0 0]
3 of 3 OK created sql incremental model dm.characters_stats .................... [INSERT 0 0]
```
Повтор на том же входе не изменяет ни одну строку

## Изменение детали корректно меняет агрегат

Меняем статус персонажа 1 в DDS (Alive → Dead) и пересобираем витрину:

```sql
UPDATE dds.dim_characters SET status='Dead' WHERE character_id=1 AND is_current;
docker compose run --rm tools dbt run
```
```
2 of 3 OK created sql incremental model dm.character_detail .................... [INSERT 0 1]
3 of 3 OK created sql incremental model dm.characters_stats .................... [INSERT 0 2]
```

Затронуты только:
- 1 строка детализации (персонаж 1),
- 2 группы агрегата: (Alive, Earth) 148→147 и (Dead, Earth) 78→79

Остальные 7 групп не пересчитывались. После возврата статуса в Alive итоги восстановлены без искажения:

```sql
SELECT SUM(total_characters) AS total, SUM(alive_characters) AS alive, SUM(dead_characters) AS dead FROM dm.characters_stats;
```
| total | alive | dead |
|---|---|---|
| 826 | 439 | 287 |