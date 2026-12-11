CREATE SCHEMA IF NOT EXISTS stg;

DROP TABLE IF EXISTS stg.characters_raw;
CREATE TABLE stg.characters_raw (
    batch_id    TEXT NOT NULL,
    id          INT  NOT NULL,
    name        TEXT,
    status      TEXT,
    species     TEXT,
    gender      TEXT,
    origin_name TEXT,
    loaded_at   TIMESTAMP NOT NULL DEFAULT NOW(),
    PRIMARY KEY (batch_id, id)
);

CREATE INDEX idx_characters_raw_latest
    ON stg.characters_raw (id, loaded_at DESC);

CREATE SCHEMA IF NOT EXISTS dds;

CREATE SCHEMA IF NOT EXISTS dm;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bi_reader') THEN
        CREATE ROLE bi_reader LOGIN PASSWORD 'bi_password';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE raw_data TO bi_reader;
GRANT USAGE ON SCHEMA dm TO bi_reader;