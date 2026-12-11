# ДЗ3 — Оптимизация: покрывающий индекс на species

**Задача:** ускорить BI/аналитический запрос "топ видов" (`GROUP BY species`), который используется в дашборде

Реальная витрина мала (826 строк), поэтому эффект индекса измерим на копии той же схемы и данных, масштабированной в 1000 раз (826 000 строк) при одинаковом запросе и входе. Тот же индекс `idx_dm_char_species (species)` создаётся на реальной таблице `dm.character_detail`

## До индекса

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT species, COUNT(*) FROM dm.bench_character
GROUP BY species ORDER BY COUNT(*) DESC LIMIT 10;
```
```
->  Parallel Seq Scan on bench_character  (actual rows=275333 ...)
      Buffers: shared hit=2176 read=8783
Execution Time: 39.171 ms
```

## После индекса `(species)`

```sql
CREATE INDEX idx_bench_species ON dm.bench_character (species);
EXPLAIN (ANALYZE, BUFFERS) SELECT species, COUNT(*) FROM dm.bench_character
GROUP BY species ORDER BY COUNT(*) DESC LIMIT 10;
```
```
->  Parallel Index Only Scan using idx_bench_species on bench_character  (actual rows=275333 ...)
      Buffers: shared hit=3 read=700
Execution Time: 32.798 ms
```

## Итог

| Метрика | Без индекса | С индексом |
|---|---|---|
| План | Parallel Seq Scan | Parallel Index Only Scan |
| Буферов чтения | 8783 | 700 |
| Сокращение чтения | — | **~12,5×** |
| Время, мс | 39,2 | 32,8 |

Покрывающий индекс `(species)` позволяет читать только страницы индекса и избежать обращения к heap-страницам таблицы, что радикально сокращает объём чтения при агрегации по `species`