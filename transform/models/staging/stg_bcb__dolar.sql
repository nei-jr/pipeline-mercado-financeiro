select
    strptime(data, '%d/%m/%Y')::date as data,
    cast(valor as double) as dolar_venda,
    extraido_em
from {{ source('bcb', 'dolar') }}
