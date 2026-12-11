select status_bucket, origin_type
from {{ ref('characters_stats') }}
group by status_bucket, origin_type
having count(*) > 1