import duckdb
import pandas as pd
import pytest

from ingestao.exportar_gold import TABELAS, exportar


def test_exporta_todas_as_tabelas_em_ordem(tmp_path):
    banco = tmp_path / "teste.duckdb"
    with duckdb.connect(str(banco)) as con:
        for tabela, ordem in TABELAS.items():
            con.execute(
                f"create table {tabela} as "
                f"select * from (values (date '2026-02-01'), (date '2026-01-01')) t({ordem})"
            )

    exportar(banco, tmp_path / "gold")

    for tabela, ordem in TABELAS.items():
        df = pd.read_parquet(tmp_path / "gold" / f"{tabela}.parquet")
        assert len(df) == 2
        assert df[ordem].is_monotonic_increasing


def test_falha_quando_falta_uma_tabela(tmp_path):
    banco = tmp_path / "vazio.duckdb"
    duckdb.connect(str(banco)).close()
    with pytest.raises(duckdb.CatalogException):
        exportar(banco, tmp_path / "gold")
