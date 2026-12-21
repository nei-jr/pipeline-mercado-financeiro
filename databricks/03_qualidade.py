# Databricks notebook source
from datetime import date, timedelta

falhas = []

def checar(nome, sql, esperado=0):
    valor = spark.sql(sql).first()[0]
    ok = valor == esperado
    print(f"{'OK  ' if ok else 'FALHA'} {nome}: {valor}")
    if not ok:
        falhas.append(nome)

# Unicidade (equivale ao teste unique do dbt)
checar("cvm sem duplicados",
       "SELECT count(*) - count(DISTINCT cnpj, id_subclasse, data) FROM workspace.silver.cvm_inf_diario")
for s in ["cdi", "selic", "selic_meta", "dolar"]:
    checar(f"{s} sem datas repetidas",
           f"SELECT count(*) - count(DISTINCT data) FROM workspace.silver.bcb_{s}")

# Nulos (equivale ao not_null)
checar("cdi sem nulos",
       "SELECT count(*) FROM workspace.silver.bcb_cdi WHERE data IS NULL OR cdi_pct_dia IS NULL")
checar("cvm sem cota nula",
       "SELECT count(*) FROM workspace.silver.cvm_inf_diario WHERE vl_quota IS NULL")

# Faixas de valores (equivale ao accepted_range)
checar("cdi entre 0 e 0,1% ao dia",
       "SELECT count(*) FROM workspace.silver.bcb_cdi WHERE cdi_pct_dia NOT BETWEEN 0 AND 0.1")
checar("ipca entre -5% e 5% ao mês",
       "SELECT count(*) FROM workspace.silver.bcb_ipca WHERE ipca_mes NOT BETWEEN -0.05 AND 0.05")

# Dados recentes (fonte que parou de atualizar sem avisar)
checar("cdi atualizado (até 7 dias)",
       "SELECT CASE WHEN max(data) >= date_sub(current_date(), 7) THEN 0 ELSE 1 END FROM workspace.silver.bcb_cdi")
checar("cvm atualizada (até 10 dias)",
       "SELECT CASE WHEN max(data) >= date_sub(current_date(), 10) THEN 0 ELSE 1 END FROM workspace.silver.cvm_inf_diario")

# Todos os fundos da lista têm dados
checar("15 fundos na silver",
       "SELECT count(DISTINCT cnpj) FROM workspace.silver.cvm_inf_diario", esperado=15)

if falhas:
    raise Exception(f"{len(falhas)} checagem(ns) falharam: {falhas}")
print("Todas as checagens passaram.")