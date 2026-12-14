"""Conexión a PostgreSQL con SQLAlchemy 2 y el driver psycopg 3."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine

from app.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # create_engine no abre ninguna conexión: solo prepara el motor.
    # connect_timeout evita que la consulta de salud se quede colgada si la base no responde.
    return create_engine(
        get_settings().database_url,
        connect_args={"connect_timeout": 3},
        pool_pre_ping=True,
    )
