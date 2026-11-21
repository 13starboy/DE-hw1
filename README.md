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
