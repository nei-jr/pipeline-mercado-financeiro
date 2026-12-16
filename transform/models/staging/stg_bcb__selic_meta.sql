select
    strptime(data, '%d/%m/%Y')::date as data,
    cast(valor as double) as selic_meta_aa,
    extraido_em
from {{ source('bcb', 'selic_meta') }}
