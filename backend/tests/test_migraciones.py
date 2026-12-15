"""Migraciones: subir, bajar, volver a subir, y que los modelos coincidan con ellas."""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app.models import Base
from tests.conftest import config_alembic


def tablas(url: str) -> set[str]:
    motor = create_engine(url)
    try:
        return set(inspect(motor).get_table_names()) - {"alembic_version"}
    finally:
        motor.dispose()


TABLAS = {"usuarios", "categorias", "productos", "variantes", "movimientos_inventario"}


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


def test_las_variantes_que_ya_existian_migran_con_stock_cero_y_sin_movimientos(url_base_real):
    config = config_alembic(url_base_real)
    motor = create_engine(url_base_real)
    try:
        command.downgrade(config, "0002")
        with motor.begin() as conexion:
            conexion.execute(text("INSERT INTO categorias (nombre) VALUES ('Jeans')"))
            conexion.execute(
                text(
                    "INSERT INTO productos (nombre, categoria_id, precio_costo, precio_venta) "
                    "VALUES ('Jean', 1, 10, 20)"
                )
            )
            conexion.execute(
                text(
                    "INSERT INTO variantes (producto_id, sku, talla, color) "
                    "VALUES (1, 'A-1', 'M', 'rojo')"
                )
            )

        command.upgrade(config, "head")

        with motor.connect() as conexion:
            assert conexion.scalar(text("SELECT stock FROM variantes")) == 0
            assert conexion.scalar(text("SELECT count(*) FROM movimientos_inventario")) == 0
    finally:
        motor.dispose()
        command.upgrade(config, "head")
        motor = create_engine(url_base_real)
        with motor.begin() as conexion:
            conexion.execute(text("TRUNCATE categorias, productos, variantes CASCADE"))
        motor.dispose()
