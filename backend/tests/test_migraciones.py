"""Migraciones: subir, bajar, volver a subir, y que los modelos coincidan con ellas."""

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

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
    "promociones",
    "devoluciones",
    "detalle_devolucion",
    "alertas_stock",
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


def indices(url: str, tabla: str) -> set[str]:
    motor = create_engine(url)
    try:
        return {i["name"] for i in inspect(motor).get_indexes(tabla)}
    finally:
        motor.dispose()


def test_la_migracion_0008_agrega_y_quita_el_indice_de_devoluciones_fecha(url_base_real):
    config = config_alembic(url_base_real)
    try:
        command.downgrade(config, "0007")
        assert "ix_devoluciones_fecha" not in indices(url_base_real, "devoluciones")
        assert "ix_devoluciones_venta_id" in indices(url_base_real, "devoluciones")

        command.upgrade(config, "head")
        assert "ix_devoluciones_fecha" in indices(url_base_real, "devoluciones")
        assert "ix_ventas_fecha" in indices(url_base_real, "ventas")
    finally:
        command.upgrade(config, "head")


def test_la_migracion_0004_agrega_y_quita_la_clave_foranea_de_compra_id(url_base_real):
    config = config_alembic(url_base_real)
    fk = "fk_movimientos_inventario_compra_id_compras"
    try:
        command.downgrade(config, "0003")
        assert tablas(url_base_real) == TABLAS - {
            "alertas_stock",
            "proveedores",
            "compras",
            "detalle_compra",
            "ventas",
            "detalle_venta",
            "promociones",
            "devoluciones",
            "detalle_devolucion",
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
        assert tablas(url_base_real) == TABLAS - {
            "alertas_stock",
            "ventas",
            "detalle_venta",
            "promociones",
            "devoluciones",
            "detalle_devolucion",
        }
        assert fk not in claves_foraneas(url_base_real, "movimientos_inventario")

        command.upgrade(config, "0005")
        assert fk in claves_foraneas(url_base_real, "movimientos_inventario")
        # En 0005 `promocion_id` aún no lleva clave foránea: `promociones` llega con la 0006.
        assert claves_foraneas(url_base_real, "detalle_venta") == {
            "fk_detalle_venta_venta_id_ventas",
            "fk_detalle_venta_variante_id_variantes",
        }
    finally:
        command.upgrade(config, "head")


def sembrar_venta_con_promocion(conexion, nombre_promocion="Camisetas 10 %"):
    """Una venta de 1 unidad (precio 20, costo 10) con 2.00 de descuento por la promoción 1."""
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
            "INSERT INTO promociones (nombre, descuento_pct, fecha_inicio, fecha_fin, creado_por) "
            "VALUES (:nombre, 10, '2026-12-01', '2026-12-31', 1)"
        ),
        {"nombre": nombre_promocion},
    )
    conexion.execute(
        text(
            "INSERT INTO ventas (usuario_id, subtotal, descuento_total, base_imponible,"
            " itbms_pct, itbms, total) VALUES (1, 20, 2, 18, 7, 1.26, 19.26)"
        )
    )


INSERTAR_DETALLE = (
    "INSERT INTO detalle_venta (venta_id, variante_id, cantidad, precio_unitario, costo_unitario,"
    " promocion_id, promocion_nombre, descuento_pct, descuento_monto, importe_bruto, importe_neto) "
    "VALUES (1, 1, 1, 20, 10, :promocion_id, :nombre, 10, :monto, 20, 20 - :monto)"
)


def test_la_migracion_0006_agrega_y_quita_promociones_y_su_clave_foranea(url_base_real):
    config = config_alembic(url_base_real)
    try:
        command.downgrade(config, "0005")
        assert tablas(url_base_real) == TABLAS - {
            "alertas_stock",
            "promociones",
            "devoluciones",
            "detalle_devolucion",
        }
        columnas = {
            c["name"] for c in inspect(create_engine(url_base_real)).get_columns("detalle_venta")
        }
        assert "promocion_nombre" not in columnas
        assert "fk_detalle_venta_promocion_id_promociones" not in claves_foraneas(
            url_base_real, "detalle_venta"
        )

        command.upgrade(config, "head")
        assert tablas(url_base_real) == TABLAS
        motor = create_engine(url_base_real)
        try:
            columnas = {c["name"] for c in inspect(motor).get_columns("detalle_venta")}
            indices = {i["name"] for i in inspect(motor).get_indexes("promociones")}
        finally:
            motor.dispose()
        assert "promocion_nombre" in columnas
        assert "ix_promociones_fecha_inicio_fecha_fin" in indices
        assert "fk_detalle_venta_promocion_id_promociones" in claves_foraneas(
            url_base_real, "detalle_venta"
        )
    finally:
        command.upgrade(config, "head")


def test_la_base_exige_el_nombre_congelado_si_y_solo_si_hay_promocion(url_base_real):
    config = config_alembic(url_base_real)
    motor = create_engine(url_base_real)
    try:
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        with motor.begin() as conexion:
            sembrar_venta_con_promocion(conexion)
        for datos in (
            {"promocion_id": 1, "nombre": None, "monto": 2},  # promoción sin nombre congelado
            {"promocion_id": None, "nombre": "Camisetas 10 %", "monto": 0},  # nombre sin promoción
        ):
            with pytest.raises(IntegrityError) as error, motor.begin() as conexion:
                conexion.execute(text(INSERTAR_DETALLE), datos)
            assert error.value.orig.diag.constraint_name == (
                "ck_detalle_venta_promocion_nombre_congelado"
            )
        with motor.begin() as conexion:  # id y nombre juntos: aceptado
            conexion.execute(
                text(INSERTAR_DETALLE), {"promocion_id": 1, "nombre": "Camisetas 10 %", "monto": 2}
            )
    finally:
        motor.dispose()
        command.downgrade(config, "base")
        command.upgrade(config, "head")


def test_la_base_rechaza_una_promocion_inexistente_y_no_deja_borrar_la_usada(url_base_real):
    config = config_alembic(url_base_real)
    motor = create_engine(url_base_real)
    try:
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        with motor.begin() as conexion:
            sembrar_venta_con_promocion(conexion)
        with pytest.raises(IntegrityError) as error, motor.begin() as conexion:
            conexion.execute(
                text(INSERTAR_DETALLE), {"promocion_id": 99, "nombre": "Fantasma", "monto": 2}
            )
        assert error.value.orig.diag.constraint_name == "fk_detalle_venta_promocion_id_promociones"

        with motor.begin() as conexion:
            conexion.execute(
                text(INSERTAR_DETALLE), {"promocion_id": 1, "nombre": "Camisetas 10 %", "monto": 2}
            )
        with pytest.raises(IntegrityError) as error, motor.begin() as conexion:  # RESTRICT
            conexion.execute(text("DELETE FROM promociones WHERE id = 1"))
        assert error.value.orig.diag.constraint_name == "fk_detalle_venta_promocion_id_promociones"
    finally:
        motor.dispose()
        command.downgrade(config, "base")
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


def test_la_migracion_0007_agrega_y_quita_las_devoluciones_y_la_clave_foranea(url_base_real):
    config = config_alembic(url_base_real)
    fk = "fk_movimientos_inventario_devolucion_id_devoluciones"
    try:
        command.downgrade(config, "0006")
        assert tablas(url_base_real) == TABLAS - {
            "alertas_stock",
            "devoluciones",
            "detalle_devolucion",
        }
        assert fk not in claves_foraneas(url_base_real, "movimientos_inventario")

        command.upgrade(config, "head")
        assert tablas(url_base_real) == TABLAS
        assert fk in claves_foraneas(url_base_real, "movimientos_inventario")
        assert claves_foraneas(url_base_real, "devoluciones") == {
            "fk_devoluciones_venta_id_ventas",
            "fk_devoluciones_usuario_id_usuarios",
        }
        assert claves_foraneas(url_base_real, "detalle_devolucion") == {
            "fk_detalle_devolucion_devolucion_id_devoluciones",
            "fk_detalle_devolucion_detalle_venta_id_detalle_venta",
        }
    finally:
        command.upgrade(config, "head")


def test_bajar_la_migracion_0007_conserva_los_movimientos_de_devolucion(url_base_real):
    config = config_alembic(url_base_real)
    motor = create_engine(url_base_real)
    try:
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        with motor.begin() as conexion:
            sembrar_venta_con_promocion(conexion)
            conexion.execute(
                text(
                    "INSERT INTO devoluciones (venta_id, usuario_id, motivo, monto_base,"
                    " monto_itbms, monto_reembolso) VALUES (1, 1, 'Talla', 18, 1.26, 19.26)"
                )
            )
            conexion.execute(
                text(
                    "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad,"
                    " stock_resultante, motivo, devolucion_id) "
                    "VALUES (1, 1, 'devolucion', 1, 3, 'Devolución #1: Talla', 1)"
                )
            )

        command.downgrade(config, "0006")

        with motor.connect() as conexion:
            assert conexion.scalar(text("SELECT devolucion_id FROM movimientos_inventario")) == 1
            assert conexion.scalar(text("SELECT stock FROM variantes")) == 2
            assert conexion.scalar(text("SELECT count(*) FROM ventas")) == 1
    finally:
        motor.dispose()
        command.downgrade(config, "base")
        command.upgrade(config, "head")


def test_la_migracion_0009_crea_alertas_stock_con_un_indice_unico_parcial(url_base_real):
    config = config_alembic(url_base_real)
    motor = create_engine(url_base_real)
    try:
        command.downgrade(config, "0008")
        assert "alertas_stock" not in tablas(url_base_real)

        command.upgrade(config, "head")
        assert "alertas_stock" in tablas(url_base_real)
        assert {"uq_alertas_stock_variante_abierta", "ix_alertas_stock_variante_id"} <= indices(
            url_base_real, "alertas_stock"
        )
        with motor.connect() as conexion:
            definicion = conexion.scalar(
                text(
                    "SELECT indexdef FROM pg_indexes "
                    "WHERE indexname = 'uq_alertas_stock_variante_abierta'"
                )
            )
        assert "UNIQUE" in definicion and "repuesta_en IS NULL" in definicion
    finally:
        motor.dispose()
        command.upgrade(config, "head")
