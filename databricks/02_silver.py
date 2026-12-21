# Databricks notebook source
from pyspark.sql import functions as F, Window

bronze_bcb = spark.table("workspace.bronze.bcb_series")

# serie -> (nome da coluna de data, nome da coluna de valor, divisor)
SERIES = {
    "cdi":        ("data", "cdi_pct_dia",   1),
    "selic":      ("data", "selic_pct_dia", 1),
    "selic_meta": ("data", "selic_meta_aa", 1),
    "dolar":      ("data", "dolar_venda",   1),
    "ipca":       ("mes",  "ipca_mes",      100),   # % -> decimal, como no dbt
}

for serie, (col_data, col_valor, divisor) in SERIES.items():
    df = (bronze_bcb
          .filter(F.col("serie") == serie)
          .select(
              F.to_date("data", "dd/MM/yyyy").alias(col_data),
              (F.col("valor").cast("double") / divisor).alias(col_valor),
              "extraido_em"))
    df.write.mode("overwrite").saveAsTable(f"workspace.silver.bcb_{serie}")
    print(f"silver.bcb_{serie}: {df.count()} linhas")

# COMMAND ----------

bronze_cvm = spark.table("workspace.bronze.cvm_inf_diario")

tipado = (bronze_cvm
    .select(
        F.col("cnpj_fundo_classe").alias("cnpj"),
        F.coalesce("id_subclasse", F.lit("")).alias("id_subclasse"),
        F.col("tp_fundo_classe").alias("tipo"),
        F.to_date("dt_comptc").alias("data"),
        F.col("vl_quota").cast("double").alias("vl_quota"),
        F.col("vl_patrim_liq").cast("double").alias("patrimonio_liquido"),
        F.col("captc_dia").cast("double").alias("captacao"),
        F.col("resg_dia").cast("double").alias("resgate"),
        F.col("nr_cotst").cast("int").alias("cotistas"),
        "extraido_em")
    .filter(F.col("vl_quota") != 0))          # cota zerada = registro inválido

# Um registro por fundo/subclasse/dia: o mais recente e, no empate,
# o do schema novo da CVM 175 (tipo começando com CLASSES)
w = (Window.partitionBy("cnpj", "id_subclasse", "data")
           .orderBy(F.col("extraido_em").desc(),
                    F.col("tipo").startswith("CLASSES").desc()))

silver_cvm = (tipado
    .withColumn("rn", F.row_number().over(w))
    .filter("rn = 1")
    .drop("rn"))

silver_cvm.write.mode("overwrite").saveAsTable("workspace.silver.cvm_inf_diario")
print(f"silver.cvm_inf_diario: {silver_cvm.count()} linhas")

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT 'cvm' AS tabela, count(*) AS linhas,
# MAGIC        count(*) - count(DISTINCT cnpj, id_subclasse, data) AS duplicados
# MAGIC FROM workspace.silver.cvm_inf_diario
# MAGIC UNION ALL
# MAGIC SELECT 'cdi', count(*), count(*) - count(DISTINCT data) FROM workspace.silver.bcb_cdi
# MAGIC UNION ALL
# MAGIC SELECT 'ipca', count(*), count(*) - count(DISTINCT mes) FROM workspace.silver.bcb_ipca