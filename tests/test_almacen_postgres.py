"""Engine de Postgres: se crea sin conectarse (sin red)."""
from almacen.repositorio import crear_engine, normalizar_url


def test_engine_postgres_sin_conectar():
    eng = crear_engine("postgresql+psycopg://u:p@/lukas?host=/cloudsql/proy:region:inst")
    assert eng.dialect.name == "postgresql"
    assert eng.pool._pre_ping is True


def test_normalizar_url():
    assert normalizar_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalizar_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalizar_url("sqlite:///x.db") == "sqlite:///x.db"


def test_sqlite_sigue_por_defecto():
    assert crear_engine("sqlite:///:memory:").dialect.name == "sqlite"
