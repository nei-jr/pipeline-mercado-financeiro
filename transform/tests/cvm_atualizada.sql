select max(data) as ultima_data
from {{ ref('stg_cvm__inf_diario') }}
having max(data) < current_date - interval 10 day
