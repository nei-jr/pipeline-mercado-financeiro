select max(data) as ultima_data
from {{ ref('stg_bcb__cdi') }}
having max(data) < current_date - interval 7 day
