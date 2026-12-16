select
    strptime(data, '%d/%m/%Y')::date as mes,
    cast(valor as double) / 100 as ipca_mes,
    extraido_em
from {{ source('bcb', 'ipca') }}
