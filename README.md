# ДЗ-1: ETL из Rick and Morty API в Postgres

## 1. Источник данных

**Название:** Rick and Morty API (REST).  
**Тип:** публичный REST API без ключа.  
**Endpoint:** `https://rickandmortyapi.com/api/character`

**Схема (поля):**

| Поле | Тип | Пример |
| :--- | :--- | :--- |
| id | int | 1 |
| name | string | "Rick Sanchez" |
| status | string | "Alive" |
| species | string | "Human" |
| gender | string | "Male" |
| origin.name | string | "Earth (C-137)" |

**Пример записи:**

```json
{"id":1,"name":"Rick Sanchez","status":"Alive","species":"Human","gender":"Male","origin":{"name":"Earth (C-137)"}}
```

**Объём:** 826 персонажей (42 страницы по 20)
**Почему выбран:** лёгкий, стабильный, без ключа, с пагинацией — подходит для демонстрации Extract

## 2. Схема целевой таблицы (`stg.characters`)

| Поле | Тип |
| :--- | :--- |
| id | INT PRIMARY KEY |
| name | TEXT NOT NULL |
| status | TEXT |
| species | TEXT |
| gender | TEXT |
| origin_name | TEXT |
| loaded_at | TIMESTAMP DEFAULT NOW() |

## 3. Архитектура пайплайна

```mermaid
flowchart LR
    A[Rick and Morty API] -->|GET, пагинация| B[Jupyter Notebook etl.ipynb]
    B -->|psycopg2, ON CONFLICT| C[(Postgres stg.characters)]
```

## 4. Как запустить

1. `git clone <repo-url> && cd DE-hw1`
2. `cp .env.example .env`
3. `docker compose up -d`
4. `python3 -m venv .venv && source .venv/bin/activate`
5. `pip install -r requirements.txt`
6. Открыть `notebooks/etl.ipynb` и запустить все ячейки (Run All)
7. Проверка: последняя ячейка выводит `cnt = 826`

## 5. Результат

```text
cnt
0  826
---------
   id          name status species  gender                    origin_name  \
0   1  Rick Sanchez  Alive   Human    Male                  Earth (C-137)   
1   2   Morty Smith  Alive   Human    Male                        unknown   
2   3  Summer Smith  Alive   Human  Female  Earth (Replacement Dimension)   
3   4    Beth Smith  Alive   Human  Female  Earth (Replacement Dimension)   
4   5   Jerry Smith  Alive   Human    Male  Earth (Replacement Dimension)   

                   loaded_at  
0 2026-11-21 03:01:10.456848  
1 2026-11-21 03:01:10.456848  
2 2026-11-21 03:01:10.456848  
3 2026-11-21 03:01:10.456848  
4 2026-11-21 03:01:10.456848
```

## 6. Что можно улучшить

- Retry с exponential backoff для HTTP-запросов
- Инкрементальная загрузка: `id > max(id)` вместо полной перезагрузки
- Вынос в Airflow DAG



--------------------------------------------------------

# ДЗ2: Airflow

Тот же источник (Rick and Morty API) как и в ДЗ1. 
В ДЗ2 используется тот же пайплайн,но переведённый в Airflow, с декомпозицией, слоями STG/DDS, DQ-проверками, SCD2 через dbt и инкрементальным обновлением DDS

## 1. Архитектура

```mermaid
flowchart LR
    A[Rick and Morty API] -->|HTTP GET| B[Airflow: extract_and_load_stg]
    B -->|append по batch_id| C[(stg.characters_raw)]
    C --> D{data_quality_stg}
    D -->|unique + not_null OK| E[dbt: dim_characters SCD2 + pre_hook]
    D -->|ошибка| F[AirflowFailException задача failed]
    E -->|incremental по row_hash| G[(dds.dim_characters)]
    G --> H[актуальная версия is_current = true]
    G --> I[история версий valid_from / valid_to]
```

| Слой | Схема | Таблица | Назначение | Гранулярность | Правило обновления |
|---|---|---|---|---|---|
| STG | stg | characters_raw | сырые данные из API | 1 строка = 1 персонаж в пакете | append по batch_id, повтор перезаписывает пакет |
| DDS | dds | dim_characters | SCD2-измерение персонажей | 1 строка = 1 версия персонажа | инкремент по row_hash, закрытие is_current |

## 2. Способ загрузки

STG:
- append по batch_id (каждый запуск — новый пакет)
- Повтор того же пакета (DELETE WHERE batch_id) перезаписывает строки без дублей

DDS:
- инкрементальная SCD2
- Ключ: character_id
- Граница отбора: row_hash (md5 от name, status, species, gender, origin_name)
- Хранение прогресса: valid_from, valid_to, is_current
- Опоздавшие записи: обрабатываются при следующем запуске — если API вернул
  актуальное значение, хеш меняется и версия обновится
- Удаления не применимы
- Повтор без изменений: получаем 0 новых версий

## 3. Декомпозиция DAG

DAG rick_morty_pipeline (dags/rick_morty_dag.py):

1. extract_and_load_stg — HTTP к API + append в stg.characters_raw по batch_id.
2. data_quality_stg — unique(id) + not_null(name).
3. dbt_run — BashOperator, вызывает dbt для STG в DDS.


## 4. Проверки качества

| Правило | Где? | Что проверяет? | Поведение |
|---|---|---|---|
| unique | data_quality_stg | id не дублируется внутри пакета | при дублях — AirflowFailException и задача failed |
| not_null | data_quality_stg | name не пустой | при null — AirflowFailException и задача failed |

логи в
Evidence: evidence/05_dq_pass.md, evidence/06_dq_fail.md

## 5. Повторный запуск

- Запуск 1 (2026-12-03):  826/826 (подробнее в evidence/01_run_success.md)
- Второй пакет (2026-12-04): STG 1652, DDS 826 - инкрементость (подробнее в evidence/02_run_second_batch.md)
- Повтор (2026-12-03):  STG 1652, DDS 826 - идемпотентность (подробнее в evidence/03_rerun_idempotent.md)

## 6. SCD2

Реализация: dbt/models/dim_characters.sql
- pre_hook закрывает is_current=true версии при изменении row_hash
- Инкрементальная вставка новых версий с valid_from=NOW(), valid_to=NULL, is_current=true
- Уникальный индекс idx_dim_characters_current гарантирует не более одной актуальной версии на character_id

Как резултат Alive переходит в Dead, 826/827 записей, 0 дублей, повтор без новых версий
Evidence: evidence/04_scd2_change.md

## 7. dbt

- Модели: dbt/models/sources.yml (source('stg', 'characters_raw')), dim_characters.sql 
- Способ инкрементальный, без unique_key (в данном случае SCD2 управляет версиями вручную)
- Вызов из DAG: BashOperator dbt_run (dbt run --profiles-dir /opt/airflow/dbt)

## 8. Воспроизводимость

    cp .env.example .env
    docker compose up -d --build

    # Airflow UI доступен по http://localhost:8080 (admin/admin)

    # Запуск дага
    docker compose exec airflow-scheduler airflow dags trigger \
      -e 2026-12-03T00:00:00+00:00 rick_morty_pipeline

Чтение результата:

    -- STG
    SELECT batch_id, COUNT(*) FROM stg.characters_raw GROUP BY batch_id;

    -- DDS: актуальные персонажи
    SELECT COUNT(*) FROM dds.dim_characters WHERE is_current = TRUE;

    -- DDS: история по одному персонажу
    SELECT * FROM dds.dim_characters WHERE character_id = 1 ORDER BY valid_from;

## 9. Evidence

Все подтверждения — в папке evidence/

- 01_run_success.md — первый успешный запуск
- 02_run_second_batch.md — второй пакет (инкременность)
- 03_rerun_idempotent.md — повтор (идемпотентность)
- 04_scd2_change.md — SCD2 (Alive в Dead)
- 05_dq_pass.md — DQ успех
- 06_dq_fail.md — DQ провал