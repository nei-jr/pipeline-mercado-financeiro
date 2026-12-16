"""Exporta as tabelas da camada gold do DuckDB para parquet, que é o que o dashboard lê."""

from pathlib import Path

import duckdb

BANCO = Path("data/warehouse.duckdb")
SAIDA = Path("data/gold")
TABELAS = {
    "fct_indicadores_diarios": "data",
    "fct_indicadores_mensais": "mes",
    "fct_fundos_diario": "cnpj, id_subclasse, data",
    "fct_fundos_resumo": "cnpj, id_subclasse",
}


def exportar(banco: Path = BANCO, saida: Path = SAIDA) -> None:
    """Grava um parquet por tabela, ordenado para que dados iguais gerem arquivos iguais."""
    saida.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(banco), read_only=True) as con:
        for tabela, ordem in TABELAS.items():
            destino = saida / f"{tabela}.parquet"
            con.execute(
                f"copy (select * from {tabela} order by {ordem}) "
                f"to '{destino.as_posix()}' (format parquet, compression zstd, parquet_version v2)"
            )
            print(f"{tabela} -> {destino.as_posix()}")


if __name__ == "__main__":
    exportar()
