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


TABLAS = {
    "usuarios",
    "categorias",
    "productos",
    "variantes",
    "movimientos_inventario",
    "proveedores",
    "compras",
    "detalle_compra",
    "ventas",
    "detalle_venta",
}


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


def claves_foraneas(url: str, tabla: str) -> set[str]:
    motor = create_engine(url)
    try:
        return {fk["name"] for fk in inspect(motor).get_foreign_keys(tabla)}
    finally:
        motor.dispose()


def test_la_migracion_0004_agrega_y_quita_la_clave_foranea_de_compra_id(url_base_real):
    config = config_alembic(url_base_real)
    fk = "fk_movimientos_inventario_compra_id_compras"
    try:
        command.downgrade(config, "0003")
        assert tablas(url_base_real) == TABLAS - {
            "proveedores",
            "compras",
            "detalle_compra",
            "ventas",
            "detalle_venta",
        }
        assert fk not in claves_foraneas(url_base_real, "movimientos_inventario")

        command.upgrade(config, "head")
        assert fk in claves_foraneas(url_base_real, "movimientos_inventario")
    finally:
        command.upgrade(config, "head")


def test_la_migracion_0005_agrega_y_quita_la_clave_foranea_de_venta_id(url_base_real):
    config = config_alembic(url_base_real)
    fk = "fk_movimientos_inventario_venta_id_ventas"
    try:
        command.downgrade(config, "0004")
        assert tablas(url_base_real) == TABLAS - {"ventas", "detalle_venta"}
        assert fk not in claves_foraneas(url_base_real, "movimientos_inventario")

        command.upgrade(config, "head")
        assert fk in claves_foraneas(url_base_real, "movimientos_inventario")
        # `promocion_id` no lleva clave foránea hasta el issue #8 (no existe `promociones`).
        assert claves_foraneas(url_base_real, "detalle_venta") == {
            "fk_detalle_venta_venta_id_ventas",
            "fk_detalle_venta_variante_id_variantes",
        }
    finally:
        command.upgrade(config, "head")


def test_bajar_la_migracion_0005_conserva_los_movimientos_de_venta(url_base_real):
    config = config_alembic(url_base_real)
    motor = create_engine(url_base_real)
    try:
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        with motor.begin() as conexion:
            conexion.execute(
                text(
                    "INSERT INTO usuarios (nombre, email, password_hash, rol) "
                    "VALUES ('A', 'a@x.com', 'h', 'administrador')"
                )
            )
            conexion.execute(text("INSERT INTO categorias (nombre) VALUES ('Jeans')"))
            conexion.execute(
                text(
                    "INSERT INTO productos (nombre, categoria_id, precio_costo, precio_venta) "
                    "VALUES ('Jean', 1, 10, 20)"
                )
            )
            conexion.execute(
                text(
                    "INSERT INTO variantes (producto_id, sku, talla, color, stock) "
                    "VALUES (1, 'A-1', 'M', 'rojo', 2)"
                )
            )
            conexion.execute(
                text(
                    "INSERT INTO ventas (usuario_id, subtotal, descuento_total, base_imponible,"
                    " itbms_pct, itbms, total) VALUES (1, 20, 0, 20, 7, 1.40, 21.40)"
                )
            )
            conexion.execute(
                text(
                    "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad,"
                    " stock_resultante, motivo, venta_id) "
                    "VALUES (1, 1, 'venta', -1, 2, 'Venta #1', 1)"
                )
            )

        command.downgrade(config, "0004")

        with motor.connect() as conexion:
            assert conexion.scalar(text("SELECT venta_id FROM movimientos_inventario")) == 1
            assert conexion.scalar(text("SELECT stock FROM variantes")) == 2
    finally:
        motor.dispose()
        command.downgrade(config, "base")
        command.upgrade(config, "head")


def test_bajar_la_migracion_0004_conserva_los_movimientos_de_compra(url_base_real):
    config = config_alembic(url_base_real)
    motor = create_engine(url_base_real)
    try:
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        with motor.begin() as conexion:
            conexion.execute(
                text(
                    "INSERT INTO usuarios (nombre, email, password_hash, rol) "
                    "VALUES ('A', 'a@x.com', 'h', 'administrador')"
                )
            )
            conexion.execute(text("INSERT INTO categorias (nombre) VALUES ('Jeans')"))
            conexion.execute(
                text(
                    "INSERT INTO productos (nombre, categoria_id, precio_costo, precio_venta) "
                    "VALUES ('Jean', 1, 10, 20)"
                )
            )
            conexion.execute(
                text(
                    "INSERT INTO variantes (producto_id, sku, talla, color, stock) "
                    "VALUES (1, 'A-1', 'M', 'rojo', 3)"
                )
            )
            conexion.execute(text("INSERT INTO proveedores (nombre) VALUES ('P')"))
            conexion.execute(
                text("INSERT INTO compras (proveedor_id, usuario_id, total) VALUES (1, 1, 30)")
            )
            conexion.execute(
                text(
                    "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad,"
                    " stock_resultante, motivo, compra_id) "
                    "VALUES (1, 1, 'entrada_compra', 3, 3, 'Compra #1', 1)"
                )
            )

        command.downgrade(config, "0003")

        with motor.connect() as conexion:
            assert conexion.scalar(text("SELECT compra_id FROM movimientos_inventario")) == 1
            assert conexion.scalar(text("SELECT stock FROM variantes")) == 3
    finally:
        motor.dispose()
        command.downgrade(config, "base")
        command.upgrade(config, "head")
