# Databricks notebook source
# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE workspace.gold.fct_fundos_diario AS
# MAGIC WITH cdi AS (
# MAGIC     SELECT data,
# MAGIC            exp(sum(ln(1 + cdi_pct_dia / 100)) OVER (ORDER BY data)) AS indice
# MAGIC     FROM workspace.silver.bcb_cdi
# MAGIC ),
# MAGIC cotas AS (
# MAGIC     SELECT f.cnpj, s.nome_curto, s.categoria, f.id_subclasse, f.data,
# MAGIC            f.vl_quota, f.patrimonio_liquido,
# MAGIC            -- substitui o ASOF JOIN: repete o último índice do CDI nos dias sem CDI
# MAGIC            last_value(c.indice, true) OVER (
# MAGIC                PARTITION BY f.cnpj, f.id_subclasse ORDER BY f.data
# MAGIC                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS indice_cdi
# MAGIC     FROM workspace.silver.cvm_inf_diario f
# MAGIC     JOIN workspace.bronze.fundos_selecionados s ON s.cnpj = f.cnpj
# MAGIC     LEFT JOIN cdi c ON c.data = f.data
# MAGIC )
# MAGIC SELECT cnpj, nome_curto, categoria, id_subclasse, data, vl_quota, patrimonio_liquido,
# MAGIC        vl_quota / lag(vl_quota) OVER w_ordem - 1           AS ret_dia,
# MAGIC        vl_quota / first_value(vl_quota) OVER w_acum - 1     AS ret_acum,
# MAGIC        indice_cdi / first_value(indice_cdi) OVER w_acum - 1 AS cdi_acum,
# MAGIC        vl_quota / max(vl_quota) OVER w_acum - 1             AS drawdown
# MAGIC FROM cotas
# MAGIC WINDOW w_ordem AS (PARTITION BY cnpj, id_subclasse ORDER BY data),
# MAGIC        w_acum  AS (PARTITION BY cnpj, id_subclasse ORDER BY data
# MAGIC                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE workspace.gold.fct_fundos_resumo AS
# MAGIC WITH resumo AS (
# MAGIC     SELECT cnpj, nome_curto, categoria, id_subclasse,
# MAGIC            min(data)                          AS inicio,
# MAGIC            max(data)                          AS fim,
# MAGIC            count(ret_dia)                     AS dias,
# MAGIC            max_by(ret_acum, data)             AS retorno_acumulado,
# MAGIC            max_by(cdi_acum, data)             AS cdi_acumulado,
# MAGIC            stddev_samp(ret_dia) * sqrt(252)   AS volatilidade_anual,
# MAGIC            min(drawdown)                      AS max_drawdown,
# MAGIC            max_by(patrimonio_liquido, data)   AS pl_atual
# MAGIC     FROM workspace.gold.fct_fundos_diario
# MAGIC     GROUP BY ALL
# MAGIC ),
# MAGIC anualizado AS (
# MAGIC     SELECT *,
# MAGIC            power(1 + retorno_acumulado, 252.0 / nullif(dias, 0)) - 1 AS retorno_anual,
# MAGIC            power(1 + cdi_acumulado,     252.0 / nullif(dias, 0)) - 1 AS cdi_anual
# MAGIC     FROM resumo
# MAGIC )
# MAGIC SELECT cnpj, nome_curto, categoria, id_subclasse, inicio, fim,
# MAGIC        retorno_acumulado, cdi_acumulado,
# MAGIC        retorno_acumulado / nullif(cdi_acumulado, 0)                  AS pct_cdi,
# MAGIC        retorno_anual, cdi_anual, volatilidade_anual,
# MAGIC        (retorno_anual - cdi_anual) / nullif(volatilidade_anual, 0)   AS sharpe,
# MAGIC        max_drawdown, pl_atual
# MAGIC FROM anualizado

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT nome_curto, categoria, fim,
# MAGIC        round(pct_cdi, 4) AS pct_cdi,
# MAGIC        round(sharpe, 4)  AS sharpe
# MAGIC FROM workspace.gold.fct_fundos_resumo
# MAGIC ORDER BY pct_cdi DESC