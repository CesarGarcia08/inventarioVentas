"""Migraciones: subir, bajar, volver a subir, y que los modelos coincidan con ellas."""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.models import Base
from tests.conftest import config_alembic


def tablas(url: str) -> set[str]:
    motor = create_engine(url)
    try:
        return set(inspect(motor).get_table_names()) - {"alembic_version"}
    finally:
        motor.dispose()


TABLAS = {"usuarios", "categorias", "productos", "variantes"}


def test_subir_bajar_y_volver_a_subir(url_base_real):
    config = config_alembic(url_base_real)
    try:
        command.downgrade(config, "base")
        assert tablas(url_base_real) == set()

        command.upgrade(config, "head")
        assert tablas(url_base_real) == TABLAS

        command.downgrade(config, "base")
        assert tablas(url_base_real) == set()

        command.upgrade(config, "head")
        assert tablas(url_base_real) == TABLAS
    finally:
        command.upgrade(config, "head")  # deja la base al día para las demás pruebas


def test_los_modelos_coinciden_con_las_migraciones(url_base_real):
    config = config_alembic(url_base_real)
    command.downgrade(config, "base")
    command.upgrade(config, "head")

    motor = create_engine(url_base_real)
    try:
        with motor.connect() as conexion:
            contexto = MigrationContext.configure(
                conexion, opts={"compare_type": True, "compare_server_default": True}
            )
            diferencias = compare_metadata(contexto, Base.metadata)
    finally:
        motor.dispose()

    assert diferencias == []
