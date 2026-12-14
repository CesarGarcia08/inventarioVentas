"""Conexión a PostgreSQL con SQLAlchemy 2 y el driver psycopg 3."""

from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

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


def get_sesion(engine: Annotated[Engine, Depends(get_engine)]) -> Iterator[Session]:
    """Una sesión por solicitud. No confirma nada sola: los servicios llaman a commit().

    Si algo falla antes del commit, se deshace todo (rollback) y la conexión vuelve al pool.
    """
    sesion = Session(engine, expire_on_commit=False)
    try:
        yield sesion
    except BaseException:
        sesion.rollback()
        raise
    finally:
        sesion.close()


SesionDep = Annotated[Session, Depends(get_sesion)]
