# Databricks notebook source
fundos = [
    ("05.943.661/0001-74", "BB DI Plus Ágil", "Renda fixa"),
    ("26.199.519/0001-34", "Itaú Privilège DI", "Renda fixa"),
    ("26.559.284/0001-44", "Trend Pós-Fixado", "Renda fixa"),
    ("05.114.716/0001-33", "Caixa Fácil Simples", "Renda fixa"),
    ("32.387.924/0001-89", "Bradesco Crédito Privado Plus", "Renda fixa"),
    ("06.015.368/0001-00", "BB Juros e Moedas", "Multimercado"),
    ("33.520.968/0001-06", "Kapitalo K10", "Multimercado"),
    ("28.947.266/0001-65", "Absolute Vertex", "Multimercado"),
    ("35.364.125/0001-85", "Itaú Kinea Apolo", "Multimercado"),
    ("36.017.731/0001-97", "Genoa Radar", "Multimercado"),
    ("32.387.966/0001-10", "Bradesco Ibovespa", "Ações"),
    ("05.100.191/0001-87", "BB Dividendos", "Ações"),
    ("10.500.884/0001-05", "Real Investor", "Ações"),
    ("26.673.556/0001-32", "Alaska Institucional", "Ações"),
    ("08.830.947/0001-31", "Guepardo Institucional", "Ações"),
]
(spark.createDataFrame(fundos, "cnpj STRING, nome_curto STRING, categoria STRING")
      .write.mode("overwrite").saveAsTable("workspace.bronze.fundos_selecionados"))

# COMMAND ----------

spark.sql("""
CREATE TABLE IF NOT EXISTS workspace.bronze.cvm_inf_diario (
    tp_fundo_classe   STRING,
    cnpj_fundo_classe STRING,
    id_subclasse      STRING,
    dt_comptc         STRING,
    vl_total          STRING,
    vl_quota          STRING,
    vl_patrim_liq     STRING,
    captc_dia         STRING,
    resg_dia          STRING,
    nr_cotst          STRING,
    mes               STRING,      
    extraido_em       TIMESTAMP
) USING DELTA
PARTITIONED BY (mes)
""")

# COMMAND ----------

import io, time, zipfile
from datetime import date, datetime
import pandas as pd
import requests

URL = "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_{mes}.zip"
HEADERS = {"User-Agent": "pipeline-mercado-financeiro/1.0"}
INICIO_PADRAO = date(2021, 1, 1)
MESES_REABERTOS = 2
RENOMEAR = {"CNPJ_FUNDO": "CNPJ_FUNDO_CLASSE", "TP_FUNDO": "TP_FUNDO_CLASSE"}
COLUNAS = ["TP_FUNDO_CLASSE", "CNPJ_FUNDO_CLASSE", "ID_SUBCLASSE", "DT_COMPTC", "VL_TOTAL",
           "VL_QUOTA", "VL_PATRIM_LIQ", "CAPTC_DIA", "RESG_DIA", "NR_COTST"]

def meses(inicio, fim):
    return [p.strftime("%Y%m") for p in pd.period_range(inicio, fim, freq="M")]

def baixar(mes, tentativas=4):
    for tentativa in range(1, tentativas + 1):
        try:
            resp = requests.get(URL.format(mes=mes), headers=HEADERS, timeout=120)
            if resp.status_code == 404:      # mês ainda não publicado
                return None
            resp.raise_for_status()
            return resp.content
        except requests.RequestException:
            if tentativa == tentativas:
                raise
            time.sleep(2 ** tentativa)

def extrair(conteudo, cnpjs):
    """Lê os CSVs do ZIP, padroniza o schema antigo/novo (Resolução CVM 175) e filtra os fundos."""
    partes = []
    with zipfile.ZipFile(io.BytesIO(conteudo)) as pacote:
        for nome in pacote.namelist():
            with pacote.open(nome) as arq:
                df = pd.read_csv(arq, sep=";", encoding="latin-1", dtype=str).rename(columns=RENOMEAR)
            if "ID_SUBCLASSE" not in df.columns:
                df["ID_SUBCLASSE"] = None
            partes.append(df.loc[df["CNPJ_FUNDO_CLASSE"].isin(cnpjs), COLUNAS])
    df = pd.concat(partes, ignore_index=True)
    return df.astype(object).where(df.notna(), None)   # NaN do pandas vira NULL de verdade

# COMMAND ----------

from pyspark.sql import functions as F

cnpjs = {r.cnpj for r in spark.table("workspace.bronze.fundos_selecionados").collect()}
carregados = {r.mes for r in spark.sql(
    "SELECT DISTINCT mes FROM workspace.bronze.cvm_inf_diario").collect()}

lista = meses(INICIO_PADRAO, date.today())
recentes = set(lista[-MESES_REABERTOS:])
schema = ", ".join(f"{c.lower()} STRING" for c in COLUNAS)

for mes in lista:
    if mes in carregados and mes not in recentes:
        continue                                  # mês antigo: congelado
    conteudo = baixar(mes)
    if conteudo is None:
        if mes in recentes:
            continue                              # mês atual ainda não saiu
        raise FileNotFoundError(f"A CVM não tem o informe diário de {mes}")
    pdf = extrair(conteudo, cnpjs)
    if pdf.empty:
        continue

    df = (spark.createDataFrame(pdf.values.tolist(), schema)
               .withColumn("mes", F.lit(mes))
               .withColumn("extraido_em", F.current_timestamp()))

    (df.write.format("delta")
       .mode("overwrite")
       .option("replaceWhere", f"mes = '{mes}'")   # troca só a partição desse mês
       .saveAsTable("workspace.bronze.cvm_inf_diario"))
    print(f"{mes}: {df.count()} linhas")

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT count(DISTINCT mes) AS meses, count(*) AS linhas,
# MAGIC        count(DISTINCT cnpj_fundo_classe) AS fundos,
# MAGIC        min(mes) AS primeiro, max(mes) AS ultimo
# MAGIC FROM workspace.bronze.cvm_inf_diario