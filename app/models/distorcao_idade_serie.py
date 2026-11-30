"""Mapeamento de leitura da view DAD10; não cria objetos no banco."""
from sqlalchemy import Column, Integer, Numeric, String, Table
from app.models.acessibilidade import dim_municipio, gold_metadata

fato_tdi_municipal = Table(
    'fato_tdi_municipal', gold_metadata,
    Column('co_municipio', Integer), Column('no_municipio', String),
    Column('ano', Integer), Column('localizacao', String),
    Column('dependencia', String), Column('indicador', String),
    Column('taxa', Numeric(asdecimal=True)), Column('disponibilidade', String),
    Column('valor_original', String), Column('sha256', String),
    Column('origem', String), Column('arquivo', String),
    Column('planilha', String), Column('linha', Integer),
)

__all__ = ['fato_tdi_municipal', 'dim_municipio']
