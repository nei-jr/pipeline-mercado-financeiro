select
    cnpj_fundo_classe as cnpj,
    coalesce(id_subclasse, '') as id_subclasse,
    tp_fundo_classe as tipo,
    cast(dt_comptc as date) as data,
    cast(vl_quota as double) as vl_quota,
    cast(vl_patrim_liq as double) as patrimonio_liquido,
    cast(captc_dia as double) as captacao,
    cast(resg_dia as double) as resgate,
    cast(nr_cotst as integer) as cotistas,
    extraido_em
from {{ source('cvm', 'inf_diario') }}
where cast(vl_quota as double) <> 0
qualify row_number() over (
    partition by cnpj_fundo_classe, coalesce(id_subclasse, ''), dt_comptc
    order by extraido_em desc, tp_fundo_classe like 'CLASSES%' desc
) = 1
