select max(valid_from) as last_load
from {{ source('dds', 'dim_characters') }}
having max(valid_from) < current_timestamp - interval '7 days'