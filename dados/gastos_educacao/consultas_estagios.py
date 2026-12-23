"""Consultas SQLAlchemy para o explorador de despesas. Sem dependência da carga."""
from pathlib import Path

from sqlalchemy import text

SQL = Path(__file__).resolve().parent / "sql"


def consulta(*, filtros=False, temporario=False):
    """Estágio omitido seleciona liquidadas. A conferência usa o schema temporário."""
    arquivo = "filtros_dad16.sql" if filtros else "consulta_dad16.sql"
    sql = (SQL / arquivo).read_text(encoding="utf-8")
    stmt = text(sql.replace("silver.", "") if temporario else sql)
    return stmt if filtros else stmt.bindparams(estagio=None)
