with actual as (
    select
        sum(total_characters) as total,
        sum(alive_characters) as alive
    from {{ ref('characters_stats') }}
),
expected as (
    select
        count(*) as total,
        count(*) filter (where status = 'Alive') as alive
    from {{ source('dds', 'dim_characters') }}
    where is_current
)
select a.*
from actual a
join expected e on true
where a.total is distinct from e.total
   or a.alive is distinct from e.alive