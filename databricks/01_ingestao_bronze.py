# Databricks notebook source
spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.bronze")
spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.silver")
spark.sql("CREATE SCHEMA IF NOT EXISTS workspace.gold")

spark.sql("""
CREATE TABLE IF NOT EXISTS workspace.bronze.bcb_series (
    serie        STRING,
    codigo_serie INT,
    data         STRING,   -- dd/MM/aaaa, como vem da API
    valor        STRING,   -- texto, como vem da API
    extraido_em  TIMESTAMP
) USING DELTA
""")

# COMMAND ----------

import time
from datetime import date, datetime, timedelta
import requests

URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
SERIES = {"cdi": 12, "selic": 11, "selic_meta": 432, "ipca": 433, "dolar": 1}
INICIO_PADRAO = date(2015, 1, 1)
HEADERS = {"User-Agent": "pipeline-mercado-financeiro/1.0", "Accept": "application/json"}
DIAS_POR_JANELA = 3285  # a API aceita no máximo 10 anos por consulta

def janelas(inicio, fim, dias=DIAS_POR_JANELA):
    atual = inicio
    while atual <= fim:
        limite = min(atual + timedelta(days=dias), fim)
        yield atual, limite
        atual = limite + timedelta(days=1)

def buscar(codigo, inicio, fim, tentativas=4):
    params = {"formato": "json",
              "dataInicial": inicio.strftime("%d/%m/%Y"),
              "dataFinal": fim.strftime("%d/%m/%Y")}
    for tentativa in range(1, tentativas + 1):
        try:
            resp = requests.get(URL.format(codigo=codigo), params=params,
                                headers=HEADERS, timeout=30)
            if resp.status_code == 404:   # período sem dados
                return []
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError):
            if tentativa == tentativas:
                raise
            time.sleep(2 ** tentativa)

# COMMAND ----------

ultimas = {
    r["serie"]: r["ultima"]
    for r in spark.sql("""
        SELECT serie, max(to_date(data, 'dd/MM/yyyy')) AS ultima
        FROM workspace.bronze.bcb_series
        GROUP BY serie
    """).collect()
}
ultimas

# COMMAND ----------

from pyspark.sql import functions as F

hoje = date.today()
extraido_em = datetime.now()
linhas = []

for nome, codigo in SERIES.items():
    ultima = ultimas.get(nome)
    inicio = ultima + timedelta(days=1) if ultima else INICIO_PADRAO
    if inicio > hoje:
        continue
    for a, b in janelas(inicio, hoje):
        for item in buscar(codigo, a, b):
            linhas.append((nome, codigo, item["data"], item["valor"], extraido_em))

print(f"{len(linhas)} linhas recebidas da API")

if linhas:
    novos = (spark.createDataFrame(
                 linhas, "serie STRING, codigo_serie INT, data STRING, valor STRING, extraido_em TIMESTAMP")
             .dropDuplicates(["serie", "data"]))
    novos.createOrReplaceTempView("novos")

    spark.sql("""
        MERGE INTO workspace.bronze.bcb_series AS alvo
        USING novos AS n
        ON alvo.serie = n.serie AND alvo.data = n.data
        WHEN NOT MATCHED THEN INSERT *
    """)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT serie, count(*) AS linhas,
# MAGIC        min(to_date(data, 'dd/MM/yyyy')) AS primeira,
# MAGIC        max(to_date(data, 'dd/MM/yyyy')) AS ultima
# MAGIC FROM workspace.bronze.bcb_series
# MAGIC GROUP BY serie
# MAGIC ORDER BY serie

# COMMAND ----------

r = requests.head("https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/", timeout=30)
print(r.status_code)