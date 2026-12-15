"""Restricciones de la base del catálogo y duplicados cuando dos solicitudes compiten."""

import threading
import time

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errores import ErrorApi
from app.models import Categoria, Producto, Variante
from app.schemas.catalogo import ProductoCambios, VarianteCrear
from app.services import categorias, productos, variantes


def ejecutar(motor, sql):
    with motor.begin() as conexion:
        conexion.execute(text(sql))


@pytest.fixture
def catalogo_minimo(motor):
    ejecutar(motor, "INSERT INTO categorias (nombre) VALUES ('Jeans')")
    ejecutar(
        motor,
        "INSERT INTO productos (nombre, categoria_id, precio_costo, precio_venta) "
        "VALUES ('Jean', 1, 10, 20)",
    )
    ejecutar(
        motor,
        "INSERT INTO variantes (producto_id, sku, talla, color) VALUES (1, 'A-1', 'M', 'rojo')",
    )


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO categorias (nombre) VALUES ('JEANS')",
        "INSERT INTO productos (nombre, categoria_id, precio_costo, precio_venta) "
        "VALUES ('X', 1, -1, 20)",
        "INSERT INTO productos (nombre, categoria_id, precio_costo, precio_venta) "
        "VALUES ('X', 1, 0, 0)",
        "INSERT INTO productos (nombre, categoria_id, precio_costo, precio_venta) "
        "VALUES ('X', 1, 30, 20)",
        "INSERT INTO productos (nombre, categoria_id, precio_costo, precio_venta) "
        "VALUES ('X', 999, 1, 2)",
        "INSERT INTO variantes (producto_id, sku, talla, color) VALUES (1, 'A-1', 'L', 'azul')",
        "INSERT INTO variantes (producto_id, sku, talla, color) VALUES (1, 'B-1', 'm', 'ROJO')",
        "INSERT INTO variantes (producto_id, sku, talla, color, stock) "
        "VALUES (1, 'B-1', 'L', 'azul', -1)",
        "INSERT INTO variantes (producto_id, sku, talla, color, stock_minimo) "
        "VALUES (1, 'B-1', 'L', 'azul', -1)",
        "DELETE FROM categorias WHERE id = 1",
        "DELETE FROM productos WHERE id = 1",
    ],
)
def test_la_base_rechaza_lo_que_las_reglas_prohiben(motor, catalogo_minimo, sql):
    with pytest.raises(IntegrityError):
        ejecutar(motor, sql)


def test_valores_por_defecto_de_la_base(motor, catalogo_minimo):
    with Session(motor) as sesion:
        producto = sesion.scalars(select(Producto)).one()
        variante = sesion.scalars(select(Variante)).one()
        assert producto.activo is True
        assert producto.creado_en is not None and producto.actualizado_en is not None
        assert (variante.stock, variante.stock_minimo) == (0, 0)


# ---------- Dos solicitudes a la vez ----------


def _competir(motor, cambiar_primero, intentar):
    """La primera sesión cambia algo sin confirmar; la segunda compite y queda esperando.

    Al confirmar la primera, la segunda ve el resultado: es el caso real de
    dos solicitudes simultáneas. Devuelve lo que ocurrió en la segunda.
    """
    resultado = {}

    def segunda():
        with Session(motor, expire_on_commit=False) as sesion:
            try:
                intentar(sesion)
            except ErrorApi as error:
                resultado["codigo"] = error.codigo
            # Tras el conflicto la sesión sigue siendo utilizable.
            resultado["sesion_util"] = sesion.scalar(select(text("1"))) == 1

    with Session(motor) as primera:
        cambiar_primero(primera)
        primera.flush()  # el cambio existe en la transacción de la primera, aún sin confirmar
        hilo = threading.Thread(target=segunda)
        hilo.start()
        time.sleep(0.5)  # la segunda espera el candado
        assert hilo.is_alive()
        primera.commit()
    hilo.join(timeout=10)
    return resultado


def test_dos_categorias_iguales_a_la_vez_dan_nombre_duplicado_sin_500(motor):
    resultado = _competir(
        motor,
        lambda s: s.add(Categoria(nombre="Jeans")),
        lambda s: categorias.crear_categoria(s, "JEANS"),
    )

    assert resultado == {"codigo": "NOMBRE_DUPLICADO", "sesion_util": True}


@pytest.mark.parametrize(
    ("sku", "talla", "esperado"),
    [
        ("A-1", "L", "SKU_DUPLICADO"),  # mismo SKU
        ("B-1", "m", "VARIANTE_DUPLICADA"),  # misma combinación
        ("A-1", "m", "SKU_DUPLICADO"),  # chocan las dos: siempre SKU
    ],
)
def test_dos_variantes_a_la_vez_se_traducen_al_codigo_correcto(motor, sku, talla, esperado):
    ejecutar(motor, "INSERT INTO categorias (nombre) VALUES ('Jeans')")
    ejecutar(
        motor,
        "INSERT INTO productos (nombre, categoria_id, precio_costo, precio_venta) "
        "VALUES ('Jean', 1, 10, 20)",
    )

    resultado = _competir(
        motor,
        lambda s: s.add(Variante(producto_id=1, sku="A-1", talla="M", color="rojo")),
        lambda s: variantes.crear_variante(
            s, 1, VarianteCrear(sku=sku, talla=talla, color="ROJO"), usuario_id=1
        ),
    )

    assert resultado == {"codigo": esperado, "sesion_util": True}


def test_dos_cambios_de_precio_a_la_vez_no_dejan_la_venta_bajo_el_costo(motor, catalogo_minimo):
    """Costo 10 y venta 20: uno sube el costo a 15 mientras otro baja la venta a 12.

    El segundo espera al primero y valida contra el costo nuevo: 422, nunca 500.
    """
    resultado = _competir(
        motor,
        lambda s: s.execute(text("UPDATE productos SET precio_costo = 15 WHERE id = 1")),
        lambda s: productos.actualizar_producto(s, 1, ProductoCambios(precio_venta="12")),
    )

    assert resultado == {"codigo": "VALIDACION_FALLIDA", "sesion_util": True}
