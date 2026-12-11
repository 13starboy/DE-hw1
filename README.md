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



--------------------------------------------------------

# ДЗ3: Аналитическая витрина и дашборд

Из подготовленного DDS (SCD2-измерение персонажей) построена аналитическая витрина `dm` и базовый дашборд в Apache Superset. Extract/Load и слои из ДЗ2 не переделывалис - витрина строится из актуальных версий `dds.dim_characters`

## 1. Проектирование

**Потребитель:** Наприер BI-аналитик каталога "Рик и Морти". Вопросы, на которые может отвечать результат:
1. Сколько всего персонажей и как они распределены по жизненному статусу (Alive/Dead/unknown)?
2. Какие происхождения (Earth/Other/unknown) представлены сильнее всего?
3. Какая доля персонажей жива и как она меняется по разрезам?

**Гранулярность и ключи:**
- `dm.character_detail` — одна строка = текущая версия персонажа, ключ `character_id`
- `dm.characters_stats` — одна строка = статус × происхождение, составной ключ `(status_bucket, origin_type)`

**Измерения:** status_bucket, origin_type, species, gender. 

**Показатели:** число персонажей, живых, погибших, доля живых

**Фильтры включения/исключения:** только актуальные версии (`is_current = TRUE`) затем статус нормализуется в `status_bucket`, а происхождение — в `origin_type` (Earth/Other/unknown)

**Физическая реализация и обновление:** 
- `character_detail` — инкрементальная таблица (ключ `character_id`, индекс на `species`)
- `characters_stats` — инкрементальная таблица (ключ `(status_bucket, origin_type)`). 
Обновление инкрементальное: изменённая деталь обновляет только затронутые группы, повтор не искажает итог

## 2. Схема пути данных

```mermaid
flowchart LR
    A[Rick and Morty API] -->|Airflow| B[(stg.characters_raw)]
    B -->|dbt SCD2| C[(dds.dim_characters)]
    C -->|dbt| D[(dm.character_detail)]
    D -->|dbt| E[(dm.characters_stats)]
    E -->|Superset| F[Дашборд]
```

## 3. Запуск и построение витрины

Данные берутся из API через пайплайн ДЗ2: Airflow DAG `rick_morty_pipeline` запрашивает API и заполняет `stg.characters_raw`, затем dbt строит `dds.dim_characters` (SCD2). Из `dds` строится витрина `dm`. Воспроизведение с нуля:

```bash
cp .env.example .env
docker compose up -d
docker compose exec airflow-scheduler airflow dags trigger \
  -e 2026-12-04T00:00:00+00:00 rick_morty_pipeline
docker compose run --rm tools dbt build --full-refresh
docker compose exec superset python /app/course_scripts/setup_bi.py
```

При первом запуске `docker compose up -d` автоматически собирает все образы (airflow, Superset) и запускает инициализацию Superset (БД метаданных и администратор) до старта веб-сервера — отдельные команды сборки/инициализации не нужны. Дождитесь готовности сервисов (первая сборка занимает время), затем запустите DAG: он скачает данные из API в `stg.characters_raw` и построит `dds.dim_characters`. После завершения DAG `dbt build` соберёт витрину и прогонит тесты, а `setup_bi.py` создаст дашборд

Если надо накчат с чистых данных, то надо сначала сбросить тома:

```bash
docker compose down -v
```

`dbt build` создаёт `dm.character_detail` (826 строк) и `dm.characters_stats` (9 строк) и прогоняет все тесты. Данные приходят из API: 826 персонажей. Результат:

```sql
SELECT SUM(total_characters) AS total, SUM(alive_characters) AS alive, SUM(dead_characters) AS dead
FROM dm.characters_stats;
-- 826 | 439 | 287
```

## 4. Обновление

Повтор `dbt run` на том же входе идемпотентен. При изменении статуса персонажа в DDS `character_detail` обновляет одну строку, `characters_stats` — только затронутые группы (подробнее в evidence/09_incremental.md)

## 5. Проверки

- `docker compose run --rm tools dbt test` — 13 data_tests (unique/not_null/accepted_values) + 4 кастомных
- `python scripts/run_checks.py` — ключ/обязательные поля и содержательная сверка витрины с DDS
- `python scripts/reconcile_bi_sql.py` — сверка показателя дашборда с SQL при одинаковых фильтрах

```
[CHECK 1 structure detail] rows=826 missing_required=0 dup_keys=0 -> PASS
[CHECK 2 structure stats] rows=9 dup_keys=0 -> PASS
[CHECK 3 content alive] mart_alive=439 dds_alive=439 -> PASS
[CHECK 4 content total] mart_total=826 dds_total=826 -> PASS
[reconcile total] BI=826 SQL=826 -> PASS
[reconcile Dead] BI=287 SQL=287 -> PASS
[reconcile Alive] BI=439 SQL=439 -> PASS
```

## 6. Дашборд (Apache Superset)

Superset: **http://localhost:13000**, пользователь **admin**, пароль **admin** (задаются через `SUPERSET_ADMIN_USERNAME`/`SUPERSET_ADMIN_PASSWORD` в `.env`). Дашборд: **http://localhost:13000/superset/dashboard/characters-dashboard/**

Подключение "Витрина Рик и Морти" указывает на `dm.characters_stats` (пользователь `bi_reader`). Дашборд содержит 5 графиков: три KPI (всего персонажей, живые, доля живых) и два разреза (по статусу и по происхождению). Два native-фильтра — **Статус** и **Происхождение** — применяются ко всем графикам

**Пример:** Фильтр "Статус = Dead" меняет KPI: 826 → 287. Скриншоты: evidence/superset_base.png, evidence/superset_filtered_dead.png

## 7. Evidence

- 07_mart_build.md — построение витрины и строки
- 08_checks.md — автоматические проверки
- 09_incremental.md — инкремент и идемпотентность
- 10_optimization.md — оптимизация (индекс, план/чтение до и после)
- 11_bi_reconcile.md — сверка BI с SQL
- superset_base.png / superset_filtered_dead.png — скриншоты дашборда