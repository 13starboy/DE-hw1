{{ config(
    materialized='incremental',
    pre_hook="""
        {% if is_incremental() %}
        UPDATE dds.dim_characters d
        SET valid_to = NOW(), is_current = FALSE
        FROM (
            SELECT DISTINCT ON (id)
                id,
                md5(COALESCE(name,'') || '|' ||
                    COALESCE(status,'') || '|' ||
                    COALESCE(species,'') || '|' ||
                    COALESCE(gender,'') || '|' ||
                    COALESCE(origin_name,'')) AS new_hash
            FROM stg.characters_raw
            ORDER BY id, loaded_at DESC
        ) src
        WHERE d.character_id = src.id
          AND d.is_current = TRUE
          AND d.row_hash <> src.new_hash
        {% endif %}
    """
) }}

WITH latest AS (
    SELECT DISTINCT ON (id)
        id,
        name,
        status,
        species,
        gender,
        origin_name
    FROM {{ source('stg', 'characters_raw') }}
    ORDER BY id, loaded_at DESC
),

src AS (
    SELECT
        id AS character_id,
        name,
        status,
        species,
        gender,
        origin_name,
        md5(COALESCE(name,'') || '|' ||
            COALESCE(status,'') || '|' ||
            COALESCE(species,'') || '|' ||
            COALESCE(gender,'') || '|' ||
            COALESCE(origin_name,'')) AS row_hash
    FROM latest
),

to_insert AS (
    SELECT s.*
    FROM src s
    {% if is_incremental() %}
    LEFT JOIN {{ this }} d
           ON d.character_id = s.character_id
          AND d.is_current = TRUE
    WHERE d.character_id IS NULL
       OR d.row_hash <> s.row_hash
    {% endif %}
)

SELECT
    character_id,
    name,
    status,
    species,
    gender,
    origin_name,
    row_hash,
    NOW()              AS valid_from,
    NULL::timestamp    AS valid_to,
    TRUE               AS is_current
FROM to_insert
