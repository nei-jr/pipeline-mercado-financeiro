with resumo as (
    select
        cnpj,
        nome_curto,
        categoria,
        id_subclasse,
        min(data) as inicio,
        max(data) as fim,
        count(ret_dia) as dias,
        arg_max(ret_acum, data) as retorno_acumulado,
        arg_max(cdi_acum, data) as cdi_acumulado,
        stddev_samp(ret_dia) * sqrt(252) as volatilidade_anual,
        min(drawdown) as max_drawdown,
        arg_max(patrimonio_liquido, data) as pl_atual
    from {{ ref('fct_fundos_diario') }}
    group by all
),

anualizado as (
    select
        *,
        power(1 + retorno_acumulado, 252.0 / nullif(dias, 0)) - 1 as retorno_anual,
        power(1 + cdi_acumulado, 252.0 / nullif(dias, 0)) - 1 as cdi_anual
    from resumo
)

select
    cnpj,
    nome_curto,
    categoria,
    id_subclasse,
    inicio,
    fim,
    retorno_acumulado,
    cdi_acumulado,
    retorno_acumulado / nullif(cdi_acumulado, 0) as pct_cdi,
    retorno_anual,
    cdi_anual,
    volatilidade_anual,
    (retorno_anual - cdi_anual) / nullif(volatilidade_anual, 0) as sharpe,
    max_drawdown,
    pl_atual
from anualizado
