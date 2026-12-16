with cdi_mensal as (
    select
        date_trunc('month', data)::date as mes,
        exp(sum(ln(1 + cdi_pct_dia / 100))) - 1 as cdi_mes
    from {{ ref('stg_bcb__cdi') }}
    group by 1
),

acumulado as (
    select
        i.mes,
        i.ipca_mes,
        c.cdi_mes,
        exp(sum(ln(1 + i.ipca_mes)) over w) - 1 as ipca_12m,
        exp(sum(ln(1 + c.cdi_mes)) over w) - 1 as cdi_12m,
        count(*) over w as meses_na_janela
    from {{ ref('stg_bcb__ipca') }} i
    join cdi_mensal c on c.mes = i.mes
    window w as (order by i.mes rows between 11 preceding and current row)
)

select
    mes,
    ipca_mes,
    cdi_mes,
    ipca_12m,
    cdi_12m,
    (1 + cdi_12m) / (1 + ipca_12m) - 1 as juro_real_12m
from acumulado
where meses_na_janela = 12
