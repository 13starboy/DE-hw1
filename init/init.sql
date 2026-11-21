CREATE SCHEMA IF NOT EXISTS stg;

CREATE TABLE IF NOT EXISTS stg.characters (
    id          INT PRIMARY KEY,
    name        TEXT NOT NULL,
    status      TEXT,
    species     TEXT,
    gender      TEXT,
    origin_name TEXT,
    loaded_at   TIMESTAMP DEFAULT NOW()
);
