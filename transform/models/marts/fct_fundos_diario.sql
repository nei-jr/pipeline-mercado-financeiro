with cdi as (
    select
        data,
        exp(sum(ln(1 + cdi_dia)) over (order by data)) as indice
    from {{ ref('fct_indicadores_diarios') }}
),

cotas as (
    select
        f.cnpj,
        s.nome_curto,
        s.categoria,
        f.id_subclasse,
        f.data,
        f.vl_quota,
        f.patrimonio_liquido,
        c.indice as indice_cdi
    from {{ ref('stg_cvm__inf_diario') }} f
    join {{ ref('fundos_selecionados') }} s on s.cnpj = f.cnpj
    asof left join cdi c on c.data <= f.data
)

select
    cnpj,
    nome_curto,
    categoria,
    id_subclasse,
    data,
    vl_quota,
    patrimonio_liquido,
    vl_quota / lag(vl_quota) over w - 1 as ret_dia,
    vl_quota / first_value(vl_quota) over w - 1 as ret_acum,
    indice_cdi / first_value(indice_cdi) over w - 1 as cdi_acum,
    vl_quota / max(vl_quota) over w - 1 as drawdown
from cotas
window w as (
    partition by cnpj, id_subclasse
    order by data
    rows between unbounded preceding and current row
)
