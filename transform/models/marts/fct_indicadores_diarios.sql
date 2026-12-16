select
    c.data,
    c.cdi_pct_dia / 100 as cdi_dia,
    s.selic_pct_dia / 100 as selic_dia,
    m.selic_meta_aa / 100 as selic_meta_aa,
    d.dolar_venda,
    d.dolar_venda / lag(d.dolar_venda) over (order by c.data) - 1 as dolar_var_dia
from {{ ref('stg_bcb__cdi') }} c
left join {{ ref('stg_bcb__selic') }} s on s.data = c.data
left join {{ ref('stg_bcb__selic_meta') }} m on m.data = c.data
left join {{ ref('stg_bcb__dolar') }} d on d.data = c.data
