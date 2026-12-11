{{ config(
    materialized='incremental',
    unique_key='character_id',
    schema='dm',
    on_schema_change='fail',
    post_hook="CREATE INDEX IF NOT EXISTS idx_dm_char_species ON {{ this }} (species);"
) }}

WITH current_chars AS (
    SELECT *
    FROM {{ ref('dim_characters') }}
    WHERE is_current
),

enriched AS (
    SELECT
        character_id,
        name,
        status,
        CASE
            WHEN COALESCE(status, '') = '' THEN 'unknown'
            ELSE status
        END AS status_bucket,
        species,
        gender,
        origin_name,
        CASE
            WHEN origin_name IS NULL OR origin_name = 'unknown' THEN 'unknown'
            WHEN origin_name LIKE 'Earth%' THEN 'Earth'
            ELSE 'Other'
        END AS origin_type,
        (origin_name IS NOT NULL
         AND origin_name <> 'unknown'
         AND origin_name LIKE 'Earth%') AS is_earth_origin,
        (species = 'Human') AS is_human,
        valid_from
    FROM current_chars
)

SELECT
    character_id,
    name,
    status,
    status_bucket,
    species,
    gender,
    origin_name,
    origin_type,
    is_earth_origin,
    is_human,
    valid_from,
    NOW() AS updated_at
FROM enriched
{% if is_incremental() %}
WHERE NOT EXISTS (
    SELECT 1
    FROM {{ this }} t
    WHERE t.character_id = enriched.character_id
      AND t.name IS NOT DISTINCT FROM enriched.name
      AND t.status IS NOT DISTINCT FROM enriched.status
      AND t.species IS NOT DISTINCT FROM enriched.species
      AND t.gender IS NOT DISTINCT FROM enriched.gender
      AND t.origin_name IS NOT DISTINCT FROM enriched.origin_name
)
{% endif %}