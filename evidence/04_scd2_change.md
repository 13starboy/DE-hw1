# Evidence 04 — SCD2: изменение атрибута status у персонажа id = 1

## Симуляция изменения

API Rick and Morty не отдаёт изменённых данных, поэтому изменение сделал
вручную в STG:

    UPDATE stg.characters_raw
    SET status = 'Dead', loaded_at = NOW()
    WHERE id = 1;

Затем делаем dbt run, которое закрывает старую версию и создает новую

## Результат

    SELECT character_id, status, valid_from, valid_to, is_current
    FROM dds.dim_characters
    WHERE character_id = 1
    ORDER BY valid_from;

| character_id | status | valid_from | valid_to | is_current |
|---|---|---|---|---|
| 1 | Alive | 00:46:29 | 00:46:49 | false |
| 1 | Dead  | 00:46:49 | NULL    | true  |

Старая версия Alive закрыта (is_current = false, valid_to заполнен)
Новая версия Dead актуальна (is_current = true, valid_to = NULL)
Интервалы действия не пересекаются

## Проверка

    SELECT 'dds current' AS what, COUNT(*) FROM dds.dim_characters WHERE is_current = TRUE
    UNION ALL
    SELECT 'dds total versions', COUNT(*) FROM dds.dim_characters;

    SELECT COUNT(*) AS characters_with_multiple_current
    FROM (
        SELECT character_id FROM dds.dim_characters
        WHERE is_current = TRUE
        GROUP BY character_id HAVING COUNT(*) > 1
    ) t;

| what | count |
|---|---:|
| dds current | 826 |
| dds total versions | 827 |
| characters_with_multiple_current | 0 |

## Повтор dbt run без изменения данных

    docker compose exec airflow-scheduler bash -c "cd /opt/airflow/dbt && dbt run --profiles-dir ."

Результат: Новых версий не появилось, dds total versions осталось 827. Это доказывает идемпотентность SCD2