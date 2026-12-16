select
    strptime(data, '%d/%m/%Y')::date as data,
    cast(valor as double) as cdi_pct_dia,
    extraido_em
from {{ source('bcb', 'cdi') }}
