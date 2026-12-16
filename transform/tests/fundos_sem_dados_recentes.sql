{{ config(severity='warn') }}

select
    s.cnpj,
    s.nome_curto,
    max(f.data) as ultima_data
from {{ ref('fundos_selecionados') }} s
left join {{ ref('stg_cvm__inf_diario') }} f on f.cnpj = s.cnpj
group by all
having max(f.data) is null or max(f.data) < current_date - interval 15 day
