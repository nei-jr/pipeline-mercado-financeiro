{{ config(warn_if='>1', error_if='>10') }}

select
    cnpj_fundo_classe,
    dt_comptc,
    vl_quota
from {{ source('cvm', 'inf_diario') }}
where cast(vl_quota as double) = 0
