select * from {{ ref('characters_stats') }}
where total_characters <= 0 or alive_characters < 0 or dead_characters < 0