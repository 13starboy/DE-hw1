{{ config(
    materialized='incremental',
    unique_key=['status_bucket', 'origin_type'],
    schema='dm'
) }}

WITH stats AS (
    SELECT
        status_bucket,
        origin_type,
        COUNT(*) AS total_characters,
        COUNT(*) FILTER (WHERE status_bucket = 'Alive') AS alive_characters,
        COUNT(*) FILTER (WHERE status_bucket = 'Dead') AS dead_characters
    FROM {{ ref('character_detail') }}
    GROUP BY status_bucket, origin_type
)

SELECT s.*
FROM stats s
{% if is_incremental() %}
LEFT JOIN {{ this }} t
       ON t.status_bucket = s.status_bucket
      AND t.origin_type = s.origin_type
WHERE t.status_bucket IS NULL
   OR t.total_characters <> s.total_characters
   OR t.alive_characters <> s.alive_characters
   OR t.dead_characters <> s.dead_characters
{% endif %}