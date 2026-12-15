"""Ventas (issue #7): CA-M4-01 a CA-M4-08 y CA-M4-14, todo o nada, validación y permisos."""

import random
import re
import threading
import time
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.errores import ErrorApi
from app.models import Usuario
from app.schemas.comun import ID_MAXIMO
from app.schemas.inventario import AjusteCrear
from app.schemas.ventas import VentaCrear
from app.services import inventario, ventas
from app.services.ventas import (
    PromocionAplicada,
    calcular_importes,
    calcular_totales,
    redondear,
)
from tests.conftest import verificar_stock_igual_a_movimientos
from tests.test_catalogo_productos import contar_selects

RUTA = "/api/ventas"
RUTA_MOVIMIENTOS = "/api/inventario/movimientos"
D = Decimal
FECHA = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?-05:00"


def codigo(respuesta):
    return respuesta.json()["error"]["codigo"]


def campos(respuesta):
    return [problema["campo"] for problema in respuesta.json()["error"]["detalle"]]


def sin_costos(texto: str) -> None:
    """RN-09: ni la clave ni su valor llegan al vendedor."""
    assert "costo" not in texto
    assert "descuento_limitado" not in texto


# ---------- Fixtures y ayudas ----------


@pytest.fixture
def tienda(api, admin, crear_producto, crear_variante, crear_categoria):
    """Variante 1: Camiseta M azul (costo 9.00, venta 20.00, stock 5).
    Variante 2: Jean slim 32 negro (costo 22.00, venta 45.50, stock 3). Usuario 1: administrador."""
    camisetas = crear_categoria("Camisetas")
    camiseta = crear_producto("Camiseta", categoria_id=camisetas["id"], costo="9.00", venta="20.00")
    jean = crear_producto("Jean slim", costo="22.00", venta="45.50")
    crear_variante(camiseta["id"], sku="CAM-M-AZU", talla="M", color="azul", stock_inicial=5)
    crear_variante(jean["id"], sku="JEAN-32-NEG", talla="32", color="negro", stock_inicial=3)
    return {"camiseta": camiseta, "jean": jean}


def art(variante_id, cantidad=1):
    return {"variante_id": variante_id, "cantidad": cantidad}


def vender(api, cabecera, articulos, **extra):
    return api.post(RUTA, json={"articulos": articulos, **extra}, headers=cabecera)


def calcular(api, cabecera, articulos, **extra):
    return api.post(f"{RUTA}/calcular", json={"articulos": articulos, **extra}, headers=cabecera)


def contar(motor, tabla):
    with motor.connect() as conexion:
        return conexion.scalar(text(f"SELECT count(*) FROM {tabla}"))


def stocks(motor):
    with motor.connect() as conexion:
        return dict(conexion.execute(text("SELECT id, stock FROM variantes ORDER BY id")).all())


def estado(motor):
    """Todo lo que una venta podría tocar: para comprobar que no cambió."""
    with motor.connect() as conexion:
        return {
            "ventas": conexion.execute(text("SELECT * FROM ventas ORDER BY id")).all(),
            "detalle": conexion.execute(text("SELECT * FROM detalle_venta ORDER BY id")).all(),
            "movimientos": conexion.execute(
                text("SELECT * FROM movimientos_inventario ORDER BY id")
            ).all(),
            "variantes": conexion.execute(text("SELECT id, stock FROM variantes")).all(),
            "productos": conexion.execute(
                text("SELECT id, precio_costo, precio_venta, activo FROM productos")
            ).all(),
        }


def usuario_id(api, cabecera):
    return api.get("/api/auth/yo", headers=cabecera).json()["id"]


def con_promocion(monkeypatch, por_variante):
    """Hasta el issue #8 no hay promociones: se simula el paso 2 de RN-12."""
    monkeypatch.setattr(
        ventas, "buscar_promocion", lambda sesion, variante: por_variante.get(variante.id)
    )


CAMISETAS_10 = PromocionAplicada(id=4, nombre="Camisetas 10 %", descuento_pct=D("10.00"))


# ---------- RN-12: el cálculo, sin base de datos ----------


def test_ejemplo_a_de_rn_12_con_promocion_del_10_por_ciento():
    camiseta = calcular_importes(D("20.00"), D("9.00"), 2, D("10.00"))
    jean = calcular_importes(D("45.50"), D("22.00"), 1, D("0.00"))
    totales = calcular_totales([camiseta, jean], D("7.00"))

    assert (camiseta.importe_bruto, camiseta.descuento_monto, camiseta.importe_neto) == (
        D("40.00"),
        D("4.00"),
        D("36.00"),
    )
    assert (jean.importe_bruto, jean.descuento_monto, jean.importe_neto) == (
        D("45.50"),
        D("0.00"),
        D("45.50"),
    )
    assert not camiseta.descuento_limitado and not jean.descuento_limitado
    assert (totales.subtotal, totales.descuento_total, totales.base_imponible) == (
        D("85.50"),
        D("4.00"),
        D("81.50"),
    )
    assert (totales.itbms, totales.total) == (D("5.71"), D("87.21"))  # 5.705 -> 5.71


def test_ejemplo_c_de_rn_12_el_piso_de_costo_limita_el_descuento():
    linea = calcular_importes(D("25.00"), D("18.00"), 2, D("40.00"))
    totales = calcular_totales([linea], D("7.00"))

    assert linea.importe_bruto == D("50.00")
    assert linea.descuento_monto == D("14.00")  # el 40 % daría 20.00; 50 - 36 = 14
    assert linea.importe_neto == D("36.00")  # no baja del costo
    assert linea.descuento_limitado is True
    assert (totales.itbms, totales.total) == (D("2.52"), D("38.52"))


def test_ca_m4_14_el_itbms_se_redondea_half_up_nunca_hacia_abajo():
    linea = calcular_importes(D("71.50"), D("10.00"), 1, D("0.00"))
    totales = calcular_totales([linea], D("7.00"))

    assert totales.base_imponible == D("71.50")
    assert totales.itbms == D("5.01")  # 71.50 x 0.07 = 5.005
    assert totales.total == D("76.51")


def test_un_descuento_de_medio_centavo_pasa_a_un_centavo():
    linea = calcular_importes(D("0.50"), D("0.00"), 1, D("1.00"))  # 0.50 x 1 % = 0.005

    assert linea.descuento_monto == D("0.01")
    assert linea.importe_neto == D("0.49")


@pytest.mark.parametrize(
    ("precio", "pct", "descuento"),
    [
        ("10.00", "10.00", "1.00"),
        ("0.04", "10.00", "0.00"),  # 0.004 -> 0.00
        ("0.05", "10.00", "0.01"),  # 0.005 -> 0.01
        ("0.15", "10.00", "0.02"),  # 0.015 -> 0.02
        ("0.25", "10.00", "0.03"),  # 0.025 -> 0.03 (half up, no half even)
        ("33.33", "33.33", "11.11"),  # 11.108889 -> 11.11
        ("19.99", "15.50", "3.10"),  # 3.098450 -> 3.10
        ("19.99", "100.00", "19.99"),
    ],
)
def test_el_descuento_se_redondea_una_sola_vez_half_up(precio, pct, descuento):
    assert calcular_importes(D(precio), D("0.00"), 1, D(pct)).descuento_monto == D(descuento)


def test_el_descuento_se_calcula_sobre_el_bruto_de_la_linea_y_no_por_unidad():
    # 0.15 x 3 = 0.45 bruto; 10 % = 0.045 -> 0.05. Por unidad (0.015 -> 0.02) x 3 daría 0.06.
    assert calcular_importes(D("0.15"), D("0.00"), 3, D("10.00")).descuento_monto == D("0.05")


def test_el_itbms_se_redondea_una_vez_sobre_la_venta_y_no_por_articulo():
    lineas = [calcular_importes(D("0.50"), D("0.00"), 1, D("0.00")) for _ in range(2)]
    totales = calcular_totales(lineas, D("7.00"))

    # Por artículo: 0.035 -> 0.04 cada uno = 0.08. Sobre la venta: 1.00 x 0.07 = 0.07.
    assert totales.itbms == D("0.07")
    assert totales.total == D("1.07")


def test_el_descuento_exactamente_en_el_piso_no_cuenta_como_limitado():
    # Precio 20, costo 10, 50 %: descuento 10.00 = máximo permitido (20 - 10).
    linea = calcular_importes(D("20.00"), D("10.00"), 1, D("50.00"))

    assert (linea.descuento_monto, linea.importe_neto) == (D("10.00"), D("10.00"))
    assert linea.descuento_limitado is False


def test_con_costo_igual_al_precio_cualquier_descuento_se_limita_a_cero():
    linea = calcular_importes(D("20.00"), D("20.00"), 3, D("10.00"))

    assert (linea.descuento_monto, linea.importe_neto) == (D("0.00"), D("60.00"))
    assert linea.descuento_limitado is True


def test_sin_promocion_no_hay_descuento_ni_limite():
    linea = calcular_importes(D("20.00"), D("20.00"), 3, D("0.00"))

    assert linea.descuento_monto == D("0.00")
    assert linea.descuento_limitado is False


def test_con_tasa_cero_el_itbms_es_cero_y_con_tasa_de_10_se_aplica_la_indicada():
    linea = calcular_importes(D("10.00"), D("1.00"), 1, D("0.00"))

    sin = calcular_totales([linea], D("0.00"))
    con = calcular_totales([linea], D("10.00"))
    assert (sin.itbms, sin.total) == (D("0.00"), D("10.00"))
    assert (con.itbms, con.total) == (D("1.00"), D("11.00"))


def test_el_redondeo_es_half_up():
    assert redondear(D("0.005")) == D("0.01")
    assert redondear(D("0.004")) == D("0.00")
    assert redondear(D("2.675")) == D("2.68")  # un float daría 2.67
    assert redondear(D("1234567.895")) == D("1234567.90")


def test_el_calculo_no_usa_float_y_conserva_los_decimales_exactos():
    linea = calcular_importes(D("0.10"), D("0.00"), 3, D("0.00"))

    assert linea.importe_bruto == D("0.30")  # con float sería 0.30000000000000004
    assert isinstance(linea.importe_bruto, Decimal)


def test_las_identidades_de_rn_12_se_cumplen_con_datos_al_azar():
    azar = random.Random(7)
    for _ in range(500):
        lineas = []
        for _ in range(azar.randint(1, 5)):
            costo = D(azar.randint(0, 10000)) / 100
            precio = max(costo + D(azar.randint(0, 10000)) / 100, D("0.01"))
            cantidad = azar.randint(1, 50)
            pct = D(azar.randint(0, 10000)) / 100
            linea = calcular_importes(precio, max(min(costo, precio), D(0)), cantidad, pct)
            assert linea.importe_neto == linea.importe_bruto - linea.descuento_monto
            assert linea.importe_neto >= min(costo, precio) * cantidad  # piso de costo (RN-19)
            assert linea.descuento_monto >= 0
            lineas.append(linea)
        totales = calcular_totales(lineas, D(azar.randint(0, 2000)) / 100)
        assert totales.base_imponible == totales.subtotal - totales.descuento_total
        assert totales.total == totales.base_imponible + totales.itbms
        assert totales.itbms == totales.itbms.quantize(D("0.01"))
        assert totales.total == totales.total.quantize(D("0.01"))


def test_buscar_promocion_todavia_no_encuentra_ninguna():
    # Issue #8 reemplaza esta función; hasta entonces no hay promociones (RN-12, paso 2).
    assert ventas.buscar_promocion(None, None) is None


# ---------- Una venta: forma de la respuesta y valores guardados ----------


def test_una_venta_sin_promocion_calcula_y_guarda_los_totales(api, admin, motor, tienda):
    respuesta = vender(api, admin, [art(1, 2), art(2, 1)])

    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert re.fullmatch(FECHA, cuerpo.pop("fecha"))
    assert cuerpo == {
        "id": 1,
        "usuario": {"id": 1, "nombre": "Admin"},
        "subtotal": "85.50",
        "descuento_total": "0.00",
        "base_imponible": "85.50",
        "itbms_pct": "7.00",
        "itbms": "5.99",  # 85.50 x 0.07 = 5.985
        "total": "91.49",
        "notas": None,
        "articulos": [
            {
                "id": 1,
                "variante_id": 1,
                "sku": "CAM-M-AZU",
                "producto": "Camiseta",
                "talla": "M",
                "color": "azul",
                "cantidad": 2,
                "precio_unitario": "20.00",
                "costo_unitario": "9.00",
                "promocion": None,
                "descuento_pct": "0.00",
                "descuento_monto": "0.00",
                "descuento_limitado": False,
                "cantidad_devuelta": 0,
                "importe_bruto": "40.00",
                "importe_neto": "40.00",
            },
            {
                "id": 2,
                "variante_id": 2,
                "sku": "JEAN-32-NEG",
                "producto": "Jean slim",
                "talla": "32",
                "color": "negro",
                "cantidad": 1,
                "precio_unitario": "45.50",
                "costo_unitario": "22.00",
                "promocion": None,
                "descuento_pct": "0.00",
                "descuento_monto": "0.00",
                "descuento_limitado": False,
                "cantidad_devuelta": 0,
                "importe_bruto": "45.50",
                "importe_neto": "45.50",
            },
        ],
    }
    assert stocks(motor) == {1: 3, 2: 2}
    verificar_stock_igual_a_movimientos(motor)


def test_ca_m4_04_ejemplo_a_con_promocion_del_10_por_ciento(api, admin, motor, tienda, monkeypatch):
    con_promocion(monkeypatch, {1: CAMISETAS_10})

    respuesta = vender(api, admin, [art(1, 2), art(2, 1)])

    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert (
        cuerpo["subtotal"],
        cuerpo["descuento_total"],
        cuerpo["base_imponible"],
        cuerpo["itbms_pct"],
        cuerpo["itbms"],
        cuerpo["total"],
    ) == ("85.50", "4.00", "81.50", "7.00", "5.71", "87.21")
    camiseta, jean = cuerpo["articulos"]
    assert camiseta["promocion"]["id"] == 4
    assert camiseta["promocion"]["descuento_pct"] == "10.00"
    assert (camiseta["descuento_pct"], camiseta["descuento_monto"]) == ("10.00", "4.00")
    assert (camiseta["importe_bruto"], camiseta["importe_neto"]) == ("40.00", "36.00")
    assert camiseta["descuento_limitado"] is False
    assert jean["promocion"] is None
    assert (jean["descuento_pct"], jean["descuento_monto"]) == ("0.00", "0.00")
    # Lo guardado en la base coincide con la respuesta.
    with motor.connect() as conexion:
        fila = conexion.execute(
            text(
                "SELECT subtotal, descuento_total, base_imponible, itbms_pct, itbms, total "
                "FROM ventas"
            )
        ).one()
        filas = conexion.execute(
            text(
                "SELECT promocion_id, descuento_pct, descuento_monto FROM detalle_venta ORDER BY id"
            )
        ).all()
    assert tuple(fila) == (D("85.50"), D("4.00"), D("81.50"), D("7.00"), D("5.71"), D("87.21"))
    assert [tuple(f) for f in filas] == [(4, D("10.00"), D("4.00")), (None, D("0.00"), D("0.00"))]


def test_el_piso_de_costo_en_una_venta_limita_el_descuento_y_solo_el_admin_lo_sabe(
    api, admin, vendedor, motor, crear_producto, crear_variante, monkeypatch
):
    # Ejemplo C: precio 25.00, costo 18.00, 2 unidades, promoción del 40 %.
    producto = crear_producto("Polo", costo="18.00", venta="25.00")
    crear_variante(producto["id"], sku="POLO", stock_inicial=4)
    con_promocion(monkeypatch, {1: PromocionAplicada(9, "Liquidación", D("40.00"))})

    de_admin = vender(api, admin, [art(1, 2)])
    de_vendedor = vender(api, vendedor, [art(1, 2)])

    assert de_admin.status_code == 201
    linea = de_admin.json()["articulos"][0]
    assert (linea["descuento_monto"], linea["importe_neto"]) == ("14.00", "36.00")
    assert linea["descuento_limitado"] is True
    assert (de_admin.json()["itbms"], de_admin.json()["total"]) == ("2.52", "38.52")
    # RN-09: el vendedor recibe el mismo cálculo, sin las claves de costo ni de límite.
    assert de_vendedor.status_code == 201
    assert de_vendedor.json()["articulos"][0]["importe_neto"] == "36.00"
    sin_costos(de_vendedor.text)
    sin_costos(api.get(f"{RUTA}/2", headers=vendedor).text)
    assert api.get(f"{RUTA}/2", headers=admin).json()["articulos"][0]["descuento_limitado"] is True


def test_ca_m4_14_por_la_api_71_50_con_itbms_7_da_5_01_y_76_51(
    api, admin, crear_producto, crear_variante
):
    producto = crear_producto("Abrigo", costo="10.00", venta="71.50")
    crear_variante(producto["id"], sku="ABR", stock_inicial=1)

    cuerpo = vender(api, admin, [art(1)]).json()

    assert (cuerpo["base_imponible"], cuerpo["itbms"], cuerpo["total"]) == (
        "71.50",
        "5.01",
        "76.51",
    )


def test_la_venta_guarda_las_notas_recortadas_y_en_blanco_queda_null(api, admin, tienda):
    creada = vender(api, admin, [art(1)], notas="  Cliente frecuente  ")

    assert creada.json()["notas"] == "Cliente frecuente"
    assert api.get(f"{RUTA}/1", headers=admin).json()["notas"] == "Cliente frecuente"
    assert vender(api, admin, [art(1)], notas="   ").json()["notas"] is None
    assert vender(api, admin, [art(1)], notas=None).json()["notas"] is None


def test_una_venta_puede_llevar_todo_el_stock_y_dejarlo_en_cero(api, admin, motor, tienda):
    assert vender(api, admin, [art(1, 5), art(2, 3)]).status_code == 201

    assert stocks(motor) == {1: 0, 2: 0}
    verificar_stock_igual_a_movimientos(motor)


def test_la_tasa_de_itbms_es_configurable_y_la_venta_guarda_la_que_uso(
    api, admin, tienda, monkeypatch
):
    monkeypatch.setattr(ventas, "tasa_itbms", lambda: D("10.00"))

    cuerpo = vender(api, admin, [art(1, 1)]).json()

    assert (cuerpo["itbms_pct"], cuerpo["itbms"], cuerpo["total"]) == ("10.00", "2.00", "22.00")


# ---------- Configuración de la tasa ----------

URL_PRUEBA = "postgresql+psycopg://u@localhost/x_test"


def ajustes(**datos):
    return Settings(_env_file=None, database_url=URL_PRUEBA, jwt_secret="a" * 32, **datos)


def test_la_tasa_de_itbms_es_7_por_defecto_y_se_lee_de_la_variable_itbms_pct(monkeypatch):
    monkeypatch.delenv("ITBMS_PCT", raising=False)
    assert ajustes().itbms_pct == D("7.00")
    monkeypatch.setenv("ITBMS_PCT", "10.50")
    assert ajustes().itbms_pct == D("10.50")


@pytest.mark.parametrize("valor", ["-1", "100.01", "7.123", "abc"])
def test_una_tasa_de_itbms_invalida_impide_arrancar(valor):
    with pytest.raises(ValueError):
        ajustes(itbms_pct=valor)


# ---------- POST /api/ventas/calcular ----------


def test_ca_m4_08_calcular_da_los_mismos_totales_y_no_guarda_ni_descuenta(
    api, admin, motor, tienda, monkeypatch
):
    con_promocion(monkeypatch, {1: CAMISETAS_10})
    antes = estado(motor)

    previa = calcular(api, admin, [art(1, 2), art(2, 1)])

    assert previa.status_code == 200, previa.text
    assert estado(motor) == antes  # nada guardado, ningún movimiento, el stock sigue igual
    vista = previa.json()
    assert "id" not in vista and "fecha" not in vista
    assert all("id" not in a for a in vista["articulos"])
    assert vista["articulos"][0]["promocion"] == {
        "id": 4,
        "nombre": "Camisetas 10 %",
        "descuento_pct": "10.00",
    }

    real = vender(api, admin, [art(1, 2), art(2, 1)]).json()
    for clave in ("usuario", "subtotal", "descuento_total", "base_imponible", "itbms_pct", "itbms"):
        assert vista[clave] == real[clave]
    assert vista["total"] == real["total"] == "87.21"
    for calculado, guardado in zip(vista["articulos"], real["articulos"], strict=True):
        guardado = {k: v for k, v in guardado.items() if k != "id"}
        # El nombre de la promoción lo guarda el issue #8; aquí se comparan solo los ids.
        calculado["promocion"] = calculado["promocion"] and calculado["promocion"]["id"]
        guardado["promocion"] = guardado["promocion"] and guardado["promocion"]["id"]
        assert calculado == guardado


def test_calcular_no_cambia_nada_aunque_se_repita(api, admin, motor, tienda):
    antes = estado(motor)

    for _ in range(3):
        assert calcular(api, admin, [art(1, 5), art(2, 3)]).status_code == 200

    assert estado(motor) == antes
    assert contar(motor, "ventas") == 0


def test_calcular_da_409_con_todos_los_articulos_sin_stock_igual_que_vender(
    api, admin, motor, tienda
):
    pedido = [art(1, 6), art(2, 4)]
    antes = estado(motor)

    previa = calcular(api, admin, pedido)
    real = vender(api, admin, pedido)

    assert previa.status_code == real.status_code == 409
    assert codigo(previa) == codigo(real) == "STOCK_INSUFICIENTE"
    assert previa.json() == real.json()
    assert real.json()["error"]["detalle"] == [
        {"variante_id": 1, "sku": "CAM-M-AZU", "solicitado": 6, "disponible": 5},
        {"variante_id": 2, "sku": "JEAN-32-NEG", "solicitado": 4, "disponible": 3},
    ]
    assert estado(motor) == antes


def test_calcular_da_los_mismos_errores_404_422_y_producto_inactivo(api, admin, motor, tienda):
    assert calcular(api, admin, [art(1), art(999)]).status_code == 404
    assert calcular(api, admin, [art(1), art(1)]).status_code == 422
    assert calcular(api, admin, [art(1, 0)]).status_code == 422
    assert calcular(api, admin, [{**art(1), "descuento": "1.00"}]).status_code == 422
    api.patch("/api/productos/1", json={"activo": False}, headers=admin)
    inactivo = calcular(api, admin, [art(1)])
    assert (inactivo.status_code, codigo(inactivo)) == (409, "PRODUCTO_INACTIVO")


def test_calcular_no_bloquea_las_variantes(api, admin, motor, tienda):
    resultado = []

    def pedir():
        resultado.append(calcular(api, admin, [art(1, 2)]).status_code)

    with motor.connect() as conexion:
        conexion.execute(text("SELECT id FROM variantes WHERE id = 1 FOR UPDATE"))
        hilo = threading.Thread(target=pedir)
        hilo.start()
        hilo.join(timeout=10)
        terminado = not hilo.is_alive()

    hilo.join(timeout=10)
    assert terminado, "calcular se quedó esperando el bloqueo de otra transacción"
    assert resultado == [200]


def test_registrar_una_venta_si_espera_el_bloqueo_de_la_variante(api, admin, motor, tienda):
    resultado = []
    hilo = threading.Thread(target=lambda: resultado.append(vender(api, admin, [art(1)])))

    with motor.connect() as conexion:
        conexion.execute(text("SELECT id FROM variantes WHERE id = 1 FOR UPDATE"))
        hilo.start()
        time.sleep(1)
        esperando = hilo.is_alive()

    hilo.join(timeout=10)
    assert esperando, "la venta debía esperar mientras otra transacción tenía la variante"
    assert resultado[0].status_code == 201


def test_calcular_con_vendedor_no_incluye_costos(api, vendedor, tienda):
    respuesta = calcular(api, vendedor, [art(1, 2), art(2)])

    assert respuesta.status_code == 200
    sin_costos(respuesta.text)
    assert respuesta.json()["total"] == "91.49"


def test_la_ruta_calcular_no_se_confunde_con_un_id(api, admin, tienda):
    assert api.get(f"{RUTA}/calcular", headers=admin).status_code == 422  # {id} no es número
    assert api.put(f"{RUTA}/calcular", headers=admin).status_code == 405


# ---------- Stock (CA-M4-01, CA-M4-02) y todo o nada ----------


def test_ca_m4_01_no_se_vende_mas_de_lo_que_hay_y_el_stock_no_cambia(
    api, admin, motor, crear_producto, crear_variante
):
    producto = crear_producto()
    crear_variante(producto["id"], stock_inicial=1)
    antes = estado(motor)

    respuesta = vender(api, admin, [art(1, 2)])

    assert respuesta.status_code == 409
    assert codigo(respuesta) == "STOCK_INSUFICIENTE"
    assert respuesta.json()["error"]["detalle"] == [
        {"variante_id": 1, "sku": "JEAN-32-NEG", "solicitado": 2, "disponible": 1}
    ]
    assert stocks(motor) == {1: 1}
    assert estado(motor) == antes


def test_una_variante_sin_stock_no_se_vende(api, admin, motor, crear_producto, crear_variante):
    producto = crear_producto()
    crear_variante(producto["id"])

    respuesta = vender(api, admin, [art(1)])

    assert (respuesta.status_code, codigo(respuesta)) == (409, "STOCK_INSUFICIENTE")
    assert respuesta.json()["error"]["detalle"][0]["disponible"] == 0


def test_ca_m4_02_con_el_segundo_articulo_sin_stock_no_se_guarda_nada(api, admin, motor, tienda):
    antes = estado(motor)

    respuesta = vender(api, admin, [art(1, 2), art(2, 4)])

    assert respuesta.status_code == 409
    assert codigo(respuesta) == "STOCK_INSUFICIENTE"
    assert [d["variante_id"] for d in respuesta.json()["error"]["detalle"]] == [2]
    assert (contar(motor, "ventas"), contar(motor, "detalle_venta")) == (0, 0)
    assert contar(motor, "movimientos_inventario") == 2  # solo los dos inventarios iniciales
    assert stocks(motor) == {1: 5, 2: 3}  # el primer artículo no se descontó
    assert estado(motor) == antes


def test_el_detalle_lista_todos_los_articulos_sin_stock_en_orden_de_variante(
    api, admin, motor, tienda
):
    respuesta = vender(api, admin, [art(2, 9), art(1, 9)])

    assert [d["variante_id"] for d in respuesta.json()["error"]["detalle"]] == [1, 2]


def test_se_vende_justo_lo_que_hay_y_la_siguiente_venta_se_rechaza(api, admin, motor, tienda):
    assert vender(api, admin, [art(2, 3)]).status_code == 201

    segunda = vender(api, admin, [art(2, 1)])

    assert (segunda.status_code, codigo(segunda)) == (409, "STOCK_INSUFICIENTE")
    assert segunda.json()["error"]["detalle"][0]["disponible"] == 0
    assert stocks(motor)[2] == 0


def test_un_fallo_despues_de_aplicar_los_movimientos_deshace_todo(
    api, admin, motor, tienda, monkeypatch
):
    """Se rompe a propósito el final de la venta: la transacción entera debe deshacerse."""
    antes = estado(motor)
    real = inventario.aplicar_movimientos

    def aplicar_y_fallar(*argumentos, **claves):
        real(*argumentos, **claves)  # ya hay venta, detalle, movimientos y stock nuevo
        raise RuntimeError("falla al final")

    monkeypatch.setattr(inventario, "aplicar_movimientos", aplicar_y_fallar)

    respuesta = vender(api, admin, [art(1, 2), art(2, 1)])

    assert respuesta.status_code == 500
    assert codigo(respuesta) == "ERROR_INTERNO"
    assert estado(motor) == antes
    monkeypatch.undo()
    assert vender(api, admin, [art(1, 2), art(2, 1)]).status_code == 201  # sin bloqueos colgados


def test_un_fallo_al_confirmar_deshace_todo(api, admin, motor, tienda, monkeypatch):
    antes = estado(motor)

    def commit_que_falla(self):
        raise RuntimeError("falla el commit")

    monkeypatch.setattr(Session, "commit", commit_que_falla)
    respuesta = vender(api, admin, [art(1, 2), art(2, 1)])
    monkeypatch.undo()

    assert respuesta.status_code == 500
    assert estado(motor) == antes


def test_un_fallo_despues_de_bloquear_y_antes_de_guardar_no_deja_nada(
    api, admin, motor, tienda, monkeypatch
):
    antes = estado(motor)

    def calculo_roto(*argumentos, **claves):
        raise RuntimeError("falla el cálculo")

    monkeypatch.setattr(ventas, "calcular_totales", calculo_roto)
    respuesta = vender(api, admin, [art(1, 2)])
    monkeypatch.undo()

    assert respuesta.status_code == 500
    assert estado(motor) == antes
    assert vender(api, admin, [art(1, 2)]).status_code == 201


def test_el_servicio_deshace_aunque_quien_lo_llama_siga_usando_la_sesion(
    api, admin, motor, tienda, monkeypatch
):
    antes = estado(motor)
    real = inventario.aplicar_movimientos

    def aplicar_y_fallar(*argumentos, **claves):
        real(*argumentos, **claves)
        raise ErrorApi(409, "STOCK_INSUFICIENTE", "simulado")

    monkeypatch.setattr(inventario, "aplicar_movimientos", aplicar_y_fallar)
    datos = VentaCrear.model_validate({"articulos": [art(1, 2), art(2, 1)]})

    with Session(motor, expire_on_commit=False) as sesion:
        usuario = sesion.get(Usuario, 1)
        with pytest.raises(ErrorApi):
            ventas.registrar_venta(sesion, usuario, datos)
        sesion.commit()  # aunque quien llama confirme después, no debe quedar nada

    assert estado(motor) == antes


def test_un_total_que_no_cabe_en_la_base_da_422_y_no_guarda_nada(
    api, admin, motor, crear_producto, crear_variante
):
    caro = crear_producto("Joya", costo="1.00", venta="9999999999.00")
    crear_variante(caro["id"], sku="JOYA", stock_inicial=3)
    antes = estado(motor)

    respuesta = vender(api, admin, [art(1, 2)])

    assert respuesta.status_code == 422
    assert campos(respuesta) == ["articulos"]
    assert estado(motor) == antes


def test_un_total_que_solo_se_pasa_por_el_itbms_da_422(
    api, admin, motor, crear_producto, crear_variante
):
    caro = crear_producto("Joya", costo="1.00", venta="9999999999.99")
    crear_variante(caro["id"], sku="JOYA", stock_inicial=3)
    antes = estado(motor)

    # 9 999 999 999.99 cabe en el subtotal, pero con ITBMS el total ya no cabe en NUMERIC(12,2).
    respuesta = vender(api, admin, [art(1, 1)])

    assert respuesta.status_code == 422
    assert estado(motor) == antes


def test_el_total_maximo_que_cabe_se_acepta(api, admin, motor, crear_producto, crear_variante):
    caro = crear_producto("Joya", costo="1.00", venta="9000000000.00")
    crear_variante(caro["id"], sku="JOYA", stock_inicial=3)

    respuesta = vender(api, admin, [art(1, 1)])

    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["total"] == "9630000000.00"


def test_una_cantidad_enorme_sin_stock_da_409_y_no_422(api, admin, tienda):
    respuesta = vender(api, admin, [art(1, ID_MAXIMO)])

    assert (respuesta.status_code, codigo(respuesta)) == (409, "STOCK_INSUFICIENTE")


# ---------- Producto inactivo (RN-08) y 404 ----------


def test_un_producto_inactivo_no_se_vende_409(api, admin, vendedor, motor, tienda):
    api.patch("/api/productos/1", json={"activo": False}, headers=admin)
    antes = estado(motor)

    for quien in (admin, vendedor):
        respuesta = vender(api, quien, [art(2), art(1)])
        assert respuesta.status_code == 409
        assert codigo(respuesta) == "PRODUCTO_INACTIVO"
        assert respuesta.json()["error"]["detalle"] == [
            {"variante_id": 1, "sku": "CAM-M-AZU", "producto": "Camiseta"}
        ]
    assert estado(motor) == antes


def test_el_producto_inactivo_se_informa_antes_que_la_falta_de_stock(api, admin, tienda):
    api.patch("/api/productos/1", json={"activo": False}, headers=admin)

    respuesta = vender(api, admin, [art(1, 99), art(2, 99)])

    assert codigo(respuesta) == "PRODUCTO_INACTIVO"


def test_se_listan_todas_las_variantes_de_productos_inactivos(
    api, admin, crear_producto, crear_variante
):
    producto = crear_producto()
    crear_variante(producto["id"], sku="A", talla="S", stock_inicial=1)
    crear_variante(producto["id"], sku="B", talla="M", stock_inicial=1)
    api.patch(f"/api/productos/{producto['id']}", json={"activo": False}, headers=admin)

    respuesta = vender(api, admin, [art(2), art(1)])

    assert [d["sku"] for d in respuesta.json()["error"]["detalle"]] == ["A", "B"]


def test_al_reactivar_el_producto_vuelve_a_venderse(api, admin, tienda):
    api.patch("/api/productos/1", json={"activo": False}, headers=admin)
    api.patch("/api/productos/1", json={"activo": True}, headers=admin)

    assert vender(api, admin, [art(1)]).status_code == 201


def test_una_variante_inexistente_da_404_y_no_guarda_nada(api, admin, motor, tienda):
    antes = estado(motor)

    for id_malo in (999, ID_MAXIMO):
        respuesta = vender(api, admin, [art(1), art(id_malo)])
        assert respuesta.status_code == 404
        assert respuesta.json()["error"]["detalle"] == {"recurso": "variante", "id": id_malo}
    assert estado(motor) == antes


# ---------- RN-13: valores congelados (CA-M4-05) ----------


def test_ca_m4_05_cambiar_el_catalogo_y_la_tasa_no_altera_la_venta_ya_hecha(
    api, admin, vendedor, motor, tienda, monkeypatch
):
    con_promocion(monkeypatch, {1: CAMISETAS_10})
    creada = vender(api, vendedor, [art(1, 2), art(2, 1)]).json()
    original = api.get(f"{RUTA}/{creada['id']}", headers=admin).json()

    api.patch(
        "/api/productos/1", json={"precio_costo": "10.00", "precio_venta": "30.00"}, headers=admin
    )
    api.patch("/api/productos/2", json={"precio_venta": "99.00"}, headers=admin)
    monkeypatch.setattr(ventas, "tasa_itbms", lambda: D("12.00"))
    con_promocion(monkeypatch, {1: PromocionAplicada(4, "Camisetas 25 %", D("25.00"))})

    despues = api.get(f"{RUTA}/{creada['id']}", headers=admin).json()

    assert despues == original
    assert despues["articulos"][0]["precio_unitario"] == "20.00"
    assert despues["articulos"][0]["costo_unitario"] == "9.00"
    assert (despues["itbms_pct"], despues["itbms"], despues["total"]) == ("7.00", "5.71", "87.21")


def test_la_venta_siguiente_si_usa_el_precio_costo_y_tasa_nuevos(api, admin, tienda, monkeypatch):
    vender(api, admin, [art(1)])
    api.patch(
        "/api/productos/1", json={"precio_costo": "10.00", "precio_venta": "30.00"}, headers=admin
    )
    monkeypatch.setattr(ventas, "tasa_itbms", lambda: D("10.00"))

    nueva = vender(api, admin, [art(1)]).json()

    assert nueva["articulos"][0]["precio_unitario"] == "30.00"
    assert nueva["articulos"][0]["costo_unitario"] == "10.00"
    assert (nueva["itbms_pct"], nueva["itbms"], nueva["total"]) == ("10.00", "3.00", "33.00")
    assert api.get(f"{RUTA}/1", headers=admin).json()["total"] == "21.40"  # la primera, intacta


def test_vender_no_cambia_el_precio_costo_ni_el_precio_del_producto(api, admin, motor, tienda):
    antes = estado(motor)["productos"]

    vender(api, admin, [art(1), art(2)])

    assert estado(motor)["productos"] == antes


# ---------- Movimientos (CA-M4-07) ----------


def test_ca_m4_07_cada_articulo_genera_un_movimiento_venta_con_origen_usuario_y_motivo(
    api, admin, vendedor, motor, tienda
):
    venta = vender(api, vendedor, [art(2, 2), art(1, 3)]).json()

    cuerpo = api.get(f"{RUTA_MOVIMIENTOS}?tipo=venta", headers=admin).json()
    assert cuerpo["total"] == 2
    por_variante = {m["variante_id"]: m for m in cuerpo["items"]}
    assert por_variante[2]["cantidad"] == -2 and por_variante[2]["stock_resultante"] == 1
    assert por_variante[1]["cantidad"] == -3 and por_variante[1]["stock_resultante"] == 2
    for movimiento in cuerpo["items"]:
        assert movimiento["venta_id"] == venta["id"]
        assert movimiento["motivo"] == f"Venta #{venta['id']}"
        assert movimiento["usuario"]["nombre"] == "Vendedor"
        assert (movimiento["compra_id"], movimiento["devolucion_id"]) == (None, None)
    verificar_stock_igual_a_movimientos(motor)


def test_los_movimientos_siguen_el_orden_de_los_articulos_enviados(api, admin, motor, tienda):
    vender(api, admin, [art(2), art(1)])

    with motor.connect() as conexion:
        orden = conexion.execute(
            text("SELECT variante_id FROM movimientos_inventario WHERE tipo = 'venta' ORDER BY id")
        ).scalars()
        assert list(orden) == [2, 1]


def test_una_venta_fallida_no_deja_movimientos_y_las_buenas_si(api, admin, motor, tienda):
    vender(api, admin, [art(1, 2)])
    vender(api, admin, [art(1, 9)])  # 409
    vender(api, admin, [art(2, 1), art(999)])  # 404
    vender(api, admin, [art(2, 1), art(2, 1)])  # 422

    assert contar(motor, "ventas") == 1
    with motor.connect() as conexion:
        assert (
            conexion.scalar(
                text("SELECT count(*) FROM movimientos_inventario WHERE tipo = 'venta'")
            )
            == 1
        )
    assert stocks(motor) == {1: 3, 2: 3}
    verificar_stock_igual_a_movimientos(motor)


# ---------- Validación del cuerpo (RN-14, CA-M4-06) ----------

VALIDO = {"variante_id": 1, "cantidad": 1}


def con_articulo(**cambios):
    return {"articulos": [{**VALIDO, **cambios}]}


def con_extra(**extra):
    return {"articulos": [VALIDO], **extra}


CUERPOS_INVALIDOS = [
    ({}, ["articulos"]),
    ({"articulos": []}, ["articulos"]),
    ({"articulos": None}, ["articulos"]),
    ({"articulos": VALIDO}, ["articulos"]),
    ({"articulos": "1"}, ["articulos"]),
    (  # más de 200 artículos
        {"articulos": [{**VALIDO, "variante_id": i} for i in range(1, 202)]},
        ["articulos"],
    ),
    ({"articulos": [VALIDO, VALIDO]}, ["articulos"]),  # variante repetida
    ({"articulos": [VALIDO, {"variante_id": 2, "cantidad": 1}, VALIDO]}, ["articulos"]),
    ({"articulos": [VALIDO, {**VALIDO, "cantidad": 7}]}, ["articulos"]),
    (con_articulo(variante_id=0), ["articulos.0.variante_id"]),
    (con_articulo(variante_id=-1), ["articulos.0.variante_id"]),
    (con_articulo(variante_id=ID_MAXIMO + 1), ["articulos.0.variante_id"]),
    (con_articulo(variante_id="1"), ["articulos.0.variante_id"]),
    (con_articulo(variante_id=1.0), ["articulos.0.variante_id"]),
    (con_articulo(variante_id=True), ["articulos.0.variante_id"]),
    (con_articulo(variante_id=None), ["articulos.0.variante_id"]),
    (con_articulo(cantidad=0), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=-3), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=1.5), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=2.0), ["articulos.0.cantidad"]),
    (con_articulo(cantidad="5"), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=True), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=None), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=ID_MAXIMO + 1), ["articulos.0.cantidad"]),
    ({"articulos": [{"variante_id": 1}]}, ["articulos.0.cantidad"]),
    ({"articulos": [{"cantidad": 1}]}, ["articulos.0.variante_id"]),
    ({"articulos": [{}]}, ["articulos.0.variante_id", "articulos.0.cantidad"]),
    # RN-14: la venta no acepta precios, costos, descuentos ni totales (CA-M4-06)
    (con_articulo(descuento="5.00"), ["articulos.0.descuento"]),
    (con_articulo(descuento=5), ["articulos.0.descuento"]),
    (con_articulo(descuento_pct="10.00"), ["articulos.0.descuento_pct"]),
    (con_articulo(descuento_monto="1.00"), ["articulos.0.descuento_monto"]),
    (con_articulo(precio_unitario="1.00"), ["articulos.0.precio_unitario"]),
    (con_articulo(precio="1.00"), ["articulos.0.precio"]),
    (con_articulo(precio_venta="1.00"), ["articulos.0.precio_venta"]),
    (con_articulo(costo_unitario="1.00"), ["articulos.0.costo_unitario"]),
    (con_articulo(promocion_id=1), ["articulos.0.promocion_id"]),
    (con_articulo(importe_neto="1.00"), ["articulos.0.importe_neto"]),
    (con_extra(descuento="5.00"), ["descuento"]),
    (con_extra(descuento_total="5.00"), ["descuento_total"]),
    (con_extra(precio_unitario="1.00"), ["precio_unitario"]),
    (con_extra(total="1.00"), ["total"]),
    (con_extra(subtotal="1.00"), ["subtotal"]),
    (con_extra(itbms="0.00"), ["itbms"]),
    (con_extra(itbms_pct="0.00"), ["itbms_pct"]),
    (con_extra(usuario_id=1), ["usuario_id"]),
    (con_extra(fecha="2026-12-14"), ["fecha"]),
    (con_extra(stock=5), ["stock"]),
    (con_extra(notas="n" * 2001), ["notas"]),
    (con_extra(notas="a\x00b"), ["notas"]),
    (con_extra(notas=5), ["notas"]),
]


@pytest.mark.parametrize(("cuerpo", "esperados"), CUERPOS_INVALIDOS)
def test_un_cuerpo_invalido_da_422_con_el_campo_correcto_y_no_guarda_nada(
    api, admin, vendedor, motor, tienda, cuerpo, esperados
):
    antes = estado(motor)

    for quien in (admin, vendedor):  # el vendedor recibe las mismas reglas (CA-M4-06)
        for ruta in (RUTA, f"{RUTA}/calcular"):
            respuesta = api.post(ruta, json=cuerpo, headers=quien)
            assert respuesta.status_code == 422, respuesta.text
            assert codigo(respuesta) == "VALIDACION_FALLIDA"
            assert sorted(campos(respuesta)) == sorted(esperados)
    assert estado(motor) == antes


def test_ca_m4_06_un_vendedor_que_envia_descuento_o_precio_recibe_422_y_no_se_crea_venta(
    api, vendedor, motor, tienda
):
    for extra in ({"descuento": "50.00"}, {"precio_unitario": "0.01"}):
        respuesta = vender(api, vendedor, [{**art(1), **extra}])
        assert respuesta.status_code == 422
    assert vender(api, vendedor, [art(1)], descuento="1.00").status_code == 422
    assert contar(motor, "ventas") == 0
    assert stocks(motor) == {1: 5, 2: 3}


def test_exactamente_200_articulos_pasan_la_validacion(api, admin, tienda):
    respuesta = vender(api, admin, [art(i) for i in range(1, 201)])

    assert respuesta.status_code == 404  # llega a buscar la variante 3, que no existe: no es 422


def test_un_cuerpo_que_no_es_un_objeto_o_no_es_json_da_422(api, admin, motor, tienda):
    antes = estado(motor)

    for contenido in (b"[]", b'"x"', b"5", b"null", b"{no es json"):
        respuesta = api.post(
            RUTA, content=contenido, headers={**admin, "Content-Type": "application/json"}
        )
        assert respuesta.status_code == 422, contenido
        assert codigo(respuesta) == "VALIDACION_FALLIDA"
    assert api.post(RUTA, headers=admin).status_code == 422
    assert estado(motor) == antes


def test_un_texto_con_sustituto_suelto_en_notas_da_422(api, admin, motor, tienda):
    antes = estado(motor)

    respuesta = api.post(
        RUTA,
        content='{"articulos": [{"variante_id": 1, "cantidad": 1}], "notas": "\\ud800"}',
        headers={**admin, "Content-Type": "application/json"},
    )

    assert respuesta.status_code == 422
    assert estado(motor) == antes


def test_las_notas_en_su_largo_maximo_se_aceptan(api, admin, tienda):
    respuesta = vender(api, admin, [art(1)], notas="n" * 2000)

    assert respuesta.status_code == 201
    assert len(respuesta.json()["notas"]) == 2000


def test_un_422_no_repite_los_valores_enviados(api, admin, tienda):
    respuesta = vender(api, admin, [art(1)], notas="secreto-\x00-12345")

    assert respuesta.status_code == 422
    assert "secreto" not in respuesta.text


# ---------- Permisos ----------


def test_administrador_y_vendedor_pueden_vender_calcular_listar_y_obtener(
    api, admin, vendedor, tienda
):
    for quien in (admin, vendedor):
        assert calcular(api, quien, [art(1)]).status_code == 200
        creada = vender(api, quien, [art(1)])
        assert creada.status_code == 201
        assert api.get(RUTA, headers=quien).status_code == 200
        assert api.get(f"{RUTA}/{creada.json()['id']}", headers=quien).status_code == 200


def test_sin_token_o_con_token_malo_da_401_en_todas_las_rutas(api, tienda):
    sin_token = [
        api.get(RUTA),
        api.get(f"{RUTA}/1"),
        api.post(RUTA, json={}),
        api.post(f"{RUTA}/calcular", json={}),
    ]
    malo = {"Authorization": "Bearer basura"}
    con_malo = [api.get(RUTA, headers=malo), api.post(RUTA, json={}, headers=malo)]

    for respuesta in sin_token:
        assert respuesta.status_code == 401
        assert codigo(respuesta) == "NO_AUTENTICADO"
    for respuesta in con_malo:
        assert respuesta.status_code == 401
        assert codigo(respuesta) == "TOKEN_INVALIDO"


def test_un_usuario_desactivado_no_puede_vender(api, motor, nuevo_usuario, cabecera, tienda):
    usuario = nuevo_usuario("baja@x.com", "vendedor", "Baja")
    with motor.begin() as conexion:
        conexion.execute(
            text("UPDATE usuarios SET activo = false WHERE id = :id"), {"id": usuario.id}
        )

    respuesta = vender(api, cabecera(usuario), [art(1)])

    assert (respuesta.status_code, codigo(respuesta)) == (403, "USUARIO_INACTIVO")
    assert contar(motor, "ventas") == 0


def test_el_vendedor_nunca_recibe_costos_ni_descuento_limitado_en_ninguna_respuesta(
    api, admin, vendedor, tienda, monkeypatch
):
    con_promocion(monkeypatch, {1: PromocionAplicada(4, "Camisetas 10 %", D("10.00"))})
    de_admin = vender(api, admin, [art(1), art(2)]).json()
    respuestas = [
        calcular(api, vendedor, [art(1, 2), art(2)]),
        vender(api, vendedor, [art(1, 2), art(2)]),
        api.get(RUTA, headers=vendedor),
        api.get(f"{RUTA}?usuario_id=1", headers=vendedor),
        api.get(f"{RUTA}/{de_admin['id']}", headers=vendedor),  # una venta que hizo el admin
        api.get(f"{RUTA}/2", headers=vendedor),
        calcular(api, vendedor, [art(1, 99)]),  # 409
        vender(api, vendedor, [art(1, 99)]),  # 409
        vender(api, vendedor, [art(999)]),  # 404
        vender(api, vendedor, [art(1), art(1)]),  # 422
    ]

    for respuesta in respuestas:
        sin_costos(respuesta.text)
    assert [r.status_code for r in respuestas] == [200, 201, 200, 200, 200, 200, 409, 409, 404, 422]
    for articulo in respuestas[1].json()["articulos"]:
        assert "costo_unitario" not in articulo
        assert "descuento_limitado" not in articulo
    # El administrador sí los ve.
    detalle = api.get(f"{RUTA}/{de_admin['id']}", headers=admin).json()["articulos"][0]
    assert detalle["costo_unitario"] == "9.00"
    assert detalle["descuento_limitado"] is False


def test_el_vendedor_ve_el_mismo_precio_y_totales_que_el_administrador(
    api, admin, vendedor, tienda
):
    creada = vender(api, admin, [art(1, 2), art(2)]).json()

    vista = api.get(f"{RUTA}/{creada['id']}", headers=vendedor).json()

    quitar = {"costo_unitario", "descuento_limitado"}
    esperado = {
        **creada,
        "articulos": [{k: v for k, v in a.items() if k not in quitar} for a in creada["articulos"]],
    }
    assert vista == esperado


# ---------- Listado y detalle ----------


def ids(cuerpo):
    return [v["id"] for v in cuerpo["items"]]


def listar(api, cabecera, consulta=""):
    respuesta = api.get(f"{RUTA}{consulta}", headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


@pytest.fixture
def historial(api, admin, vendedor, motor, tienda):
    """Cinco ventas de una unidad. Usuarios: 1 admin (ventas 1, 3 y 5), 2 vendedor (2 y 4).
    Fechas (hora de Panamá): 13/12 07:00, 13/12 23:59:59, 14/12 00:00, 14/12 23:30 y 15/12 00:00."""
    quien = [admin, vendedor, admin, vendedor, admin]
    for cabecera in quien:
        assert vender(api, cabecera, [art(1)]).status_code == 201
    fechas = [
        "2026-12-13 07:00:00-05",
        "2026-12-13 23:59:59-05",
        "2026-12-14 00:00:00-05",
        "2026-12-14 23:30:00-05",
        "2026-12-15 00:00:00-05",
    ]
    with motor.begin() as conexion:
        for n, fecha in enumerate(fechas, start=1):
            conexion.execute(
                text("UPDATE ventas SET fecha = :f WHERE id = :id"), {"f": fecha, "id": n}
            )
    return {"admin": usuario_id(api, admin), "vendedor": usuario_id(api, vendedor)}


def test_el_listado_va_del_mas_reciente_al_mas_antiguo_sin_articulos(api, admin, historial):
    cuerpo = listar(api, admin)

    assert ids(cuerpo) == [5, 4, 3, 2, 1]
    assert (cuerpo["total"], cuerpo["pagina"], cuerpo["tamano"]) == (5, 1, 20)
    primero = cuerpo["items"][0]
    assert set(primero) == {
        "id",
        "fecha",
        "usuario",
        "subtotal",
        "descuento_total",
        "base_imponible",
        "itbms_pct",
        "itbms",
        "total",
        "notas",
    }
    assert primero["fecha"] == "2026-12-15T00:00:00-05:00"
    assert primero["total"] == "21.40"
    assert primero["usuario"] == {"id": 1, "nombre": "Admin"}


def test_el_vendedor_ve_las_ventas_de_todos_sin_costos(api, vendedor, historial):
    cuerpo = listar(api, vendedor)

    assert ids(cuerpo) == [5, 4, 3, 2, 1]
    assert {v["usuario"]["nombre"] for v in cuerpo["items"]} == {"Admin", "Vendedor"}
    sin_costos(str(cuerpo))


def test_filtro_por_usuario(api, admin, vendedor, historial):
    assert ids(listar(api, admin, f"?usuario_id={historial['admin']}")) == [5, 3, 1]
    assert ids(listar(api, vendedor, f"?usuario_id={historial['vendedor']}")) == [4, 2]
    assert listar(api, admin, "?usuario_id=999")["items"] == []


def test_las_fechas_son_dias_de_panama_e_inclusivos(api, admin, historial):
    assert ids(listar(api, admin, "?desde=2026-12-14&hasta=2026-12-14")) == [4, 3]
    assert ids(listar(api, admin, "?desde=2026-12-14")) == [5, 4, 3]
    assert ids(listar(api, admin, "?hasta=2026-12-13")) == [2, 1]
    assert ids(listar(api, admin, "?desde=2026-12-13&hasta=2026-12-15")) == [5, 4, 3, 2, 1]
    assert ids(listar(api, admin, "?desde=2026-12-16")) == []
    assert listar(api, admin, "?desde=0001-01-01&hasta=9999-12-31")["total"] == 5
    assert listar(api, admin, "?desde=9999-12-31")["total"] == 0


def test_filtros_combinados_y_paginacion(api, admin, historial):
    combinado = listar(api, admin, f"?usuario_id={historial['admin']}&desde=2026-12-14")
    assert (ids(combinado), combinado["total"]) == ([5, 3], 2)

    pagina = listar(api, admin, "?tamano=2&pagina=2")
    assert (ids(pagina), pagina["total"], pagina["pagina"], pagina["tamano"]) == ([3, 2], 5, 2, 2)
    assert ids(listar(api, admin, "?tamano=2&pagina=3")) == [1]
    vacia = listar(api, admin, "?pagina=9")
    assert (vacia["items"], vacia["total"]) == ([], 5)


def test_desde_posterior_a_hasta_da_422_en_el_campo_hasta(api, admin, historial):
    respuesta = api.get(f"{RUTA}?desde=2026-12-15&hasta=2026-12-14", headers=admin)

    assert respuesta.status_code == 422
    assert campos(respuesta) == ["hasta"]


@pytest.mark.parametrize(
    "consulta",
    [
        "?desde=14-12-2026",
        "?desde=2026-02-30",
        "?hasta=ayer",
        "?usuario_id=0",
        "?usuario_id=2147483648",
        "?usuario_id=abc",
        "?tamano=0",
        "?tamano=101",
        "?pagina=0",
        "?pagina=1000001",
    ],
)
def test_filtros_invalidos_dan_422(api, admin, consulta):
    assert api.get(f"{RUTA}{consulta}", headers=admin).status_code == 422


def test_sin_ventas_el_listado_esta_vacio(api, admin, tienda):
    assert listar(api, admin) == {"items": [], "total": 0, "pagina": 1, "tamano": 20}


def test_obtener_una_venta_devuelve_lo_mismo_que_el_post(api, admin, tienda):
    creada = vender(api, admin, [art(1, 2), art(2)], notas="x").json()

    obtenida = api.get(f"{RUTA}/{creada['id']}", headers=admin)

    assert obtenida.status_code == 200
    assert obtenida.json() == creada
    assert [a["sku"] for a in creada["articulos"]] == ["CAM-M-AZU", "JEAN-32-NEG"]
    assert [a["cantidad_devuelta"] for a in creada["articulos"]] == [0, 0]


def test_los_articulos_salen_en_el_orden_enviado(api, admin, tienda):
    creada = vender(api, admin, [art(2), art(1)]).json()

    assert [a["variante_id"] for a in creada["articulos"]] == [2, 1]
    guardada = api.get(f"{RUTA}/1", headers=admin).json()
    assert [a["variante_id"] for a in guardada["articulos"]] == [2, 1]


def test_obtener_una_venta_inexistente_da_404_con_detalle(api, admin, vendedor):
    for cabecera in (admin, vendedor):
        respuesta = api.get(f"{RUTA}/999", headers=cabecera)
        assert respuesta.status_code == 404
        assert respuesta.json()["error"]["detalle"] == {"recurso": "venta", "id": 999}
    assert api.get(f"{RUTA}/{ID_MAXIMO + 1}", headers=admin).status_code == 404
    assert api.get(f"{RUTA}/0", headers=admin).status_code == 404


def test_un_id_que_no_es_numero_da_422(api, admin):
    assert api.get(f"{RUTA}/abc", headers=admin).status_code == 422


def test_no_hay_rutas_para_editar_ni_borrar_ventas(api, admin, tienda):
    venta = vender(api, admin, [art(1)]).json()

    for metodo in (api.put, api.patch, api.delete):
        respuesta = metodo(f"{RUTA}/{venta['id']}", headers=admin)
        assert respuesta.status_code == 405
        assert codigo(respuesta) == "METODO_NO_PERMITIDO"
    for metodo in (api.put, api.patch, api.delete):
        assert metodo(RUTA, headers=admin).status_code == 405


def test_el_listado_no_hace_una_consulta_por_fila(api, admin, motor, historial):
    una = contar_selects(motor, lambda: api.get(f"{RUTA}?tamano=1", headers=admin))
    todas = contar_selects(motor, lambda: api.get(RUTA, headers=admin))

    assert una == todas


def test_detallar_una_venta_no_hace_una_consulta_por_articulo(
    api, admin, motor, crear_producto, crear_variante
):
    producto = crear_producto()
    for n in range(8):
        crear_variante(producto["id"], sku=f"M-{n}", talla=str(n), stock_inicial=2)
    uno = vender(api, admin, [art(1)]).json()
    ocho = vender(api, admin, [art(n) for n in range(1, 9)]).json()

    consultas_uno = contar_selects(motor, lambda: api.get(f"{RUTA}/{uno['id']}", headers=admin))
    consultas_ocho = contar_selects(motor, lambda: api.get(f"{RUTA}/{ocho['id']}", headers=admin))

    assert consultas_uno == consultas_ocho


def test_calcular_y_vender_no_hacen_una_consulta_por_articulo(
    api, admin, motor, crear_producto, crear_variante
):
    producto = crear_producto()
    for n in range(8):
        crear_variante(producto["id"], sku=f"M-{n}", talla=str(n), stock_inicial=5)

    uno = contar_selects(motor, lambda: calcular(api, admin, [art(1)]))
    ocho = contar_selects(motor, lambda: calcular(api, admin, [art(n) for n in range(1, 9)]))
    uno_v = contar_selects(motor, lambda: vender(api, admin, [art(1)]))
    ocho_v = contar_selects(motor, lambda: vender(api, admin, [art(n) for n in range(2, 9)]))

    assert uno == ocho
    assert uno_v == ocho_v


# ---------- Concurrencia (CA-M4-03, RN-22) ----------


def vender_en_sesion(motor, id_usuario, articulos):
    datos = VentaCrear.model_validate({"articulos": articulos})
    with Session(motor, expire_on_commit=False) as sesion:
        return ventas.registrar_venta(sesion, sesion.get(Usuario, id_usuario), datos)


def ajustar_variante(motor, id_usuario, variante_id):
    """Un ajuste por daño de 1 unidad (compite con una venta por la misma unidad)."""
    with Session(motor, expire_on_commit=False) as sesion:
        ajuste = AjusteCrear(variante_id=variante_id, tipo="dano", cantidad=1, motivo="Daño")
        inventario.ajustar_inventario(sesion, id_usuario, ajuste)
        sesion.commit()


def competir(trabajos):
    """Corre todas las funciones a la vez (con una barrera). Devuelve, por cada una, el código
    de su `ErrorApi`, la excepción inesperada o `"ok"`."""
    barrera = threading.Barrier(len(trabajos))
    resultados = [None] * len(trabajos)

    def correr(n, trabajo):
        try:
            barrera.wait(timeout=10)
            trabajo()
            resultados[n] = "ok"
        except ErrorApi as error:
            resultados[n] = error.codigo
        except Exception as error:  # noqa: BLE001 - se informa al terminar
            resultados[n] = error

    hilos = [threading.Thread(target=correr, args=(n, t)) for n, t in enumerate(trabajos)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)
    assert not any(hilo.is_alive() for hilo in hilos), "se quedaron esperando (bloqueo)"
    return resultados


def test_ca_m4_03_dos_ventas_de_la_ultima_unidad_una_gana_y_la_otra_da_409(
    motor, nuevo_usuario, crear_producto, crear_variante
):
    id_usuario = nuevo_usuario("v@x.com", "vendedor", "V").id
    producto = crear_producto()
    for ronda in range(1, 11):
        variante = crear_variante(
            producto["id"], sku=f"U-{ronda}", talla=str(ronda), stock_inicial=1
        )
        vender_una = lambda v=variante: vender_en_sesion(  # noqa: E731
            motor, id_usuario, [art(v["id"])]
        )

        resultados = competir([vender_una, vender_una])

        assert sorted(resultados) == ["STOCK_INSUFICIENTE", "ok"], resultados
        assert stocks(motor)[variante["id"]] == 0  # nunca negativo

    assert contar(motor, "ventas") == 10
    assert contar(motor, "detalle_venta") == 10
    verificar_stock_igual_a_movimientos(motor)


def test_ca_m4_03_por_la_api_dos_vendedores_compiten_por_la_ultima_unidad(
    api, admin, vendedor, motor, crear_producto, crear_variante
):
    producto = crear_producto()
    crear_variante(producto["id"], stock_inicial=1)
    respuestas = []

    def pedir(cabecera):
        respuestas.append(vender(api, cabecera, [art(1)]))

    hilos = [threading.Thread(target=pedir, args=(c,)) for c in (admin, vendedor)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)

    assert sorted(r.status_code for r in respuestas) == [201, 409]
    perdedora = next(r for r in respuestas if r.status_code == 409)
    assert codigo(perdedora) == "STOCK_INSUFICIENTE"
    assert perdedora.json()["error"]["detalle"][0]["disponible"] == 0
    assert stocks(motor) == {1: 0}
    assert (contar(motor, "ventas"), contar(motor, "detalle_venta")) == (1, 1)
    verificar_stock_igual_a_movimientos(motor)


def test_muchas_ventas_a_la_vez_venden_exactamente_el_stock_que_hay(
    motor, nuevo_usuario, crear_producto, crear_variante
):
    id_usuario = nuevo_usuario("v@x.com", "vendedor", "V").id
    producto = crear_producto()
    crear_variante(producto["id"], stock_inicial=3)

    resultados = competir([lambda: vender_en_sesion(motor, id_usuario, [art(1)])] * 8)

    assert sorted(resultados) == ["STOCK_INSUFICIENTE"] * 5 + ["ok"] * 3
    assert stocks(motor) == {1: 0}
    assert contar(motor, "ventas") == 3
    verificar_stock_igual_a_movimientos(motor)


def test_ventas_con_las_variantes_en_orden_opuesto_no_se_bloquean_entre_si(
    motor, nuevo_usuario, crear_producto, crear_variante
):
    id_usuario = nuevo_usuario("v@x.com", "vendedor", "V").id
    producto = crear_producto()
    for n in (1, 2, 3):
        crear_variante(producto["id"], sku=f"V-{n}", talla=str(n), stock_inicial=40)

    for _ in range(20):
        resultados = competir(
            [
                lambda: vender_en_sesion(motor, id_usuario, [art(1), art(2), art(3)]),
                lambda: vender_en_sesion(motor, id_usuario, [art(3), art(2), art(1)]),
            ]
        )
        assert resultados == ["ok", "ok"], resultados

    assert stocks(motor) == {1: 0, 2: 0, 3: 0}
    verificar_stock_igual_a_movimientos(motor)


def test_una_venta_y_un_ajuste_por_la_ultima_unidad_no_dejan_stock_negativo(
    motor, nuevo_usuario, crear_producto, crear_variante
):
    id_usuario = nuevo_usuario("a@x.com", "administrador", "A").id
    producto = crear_producto()
    for variante_id in range(1, 6):
        crear_variante(
            producto["id"], sku=f"U-{variante_id}", talla=str(variante_id), stock_inicial=1
        )

        resultados = competir(
            [
                lambda v=variante_id: vender_en_sesion(motor, id_usuario, [art(v)]),
                lambda v=variante_id: ajustar_variante(motor, id_usuario, v),
            ]
        )

        assert sorted(resultados) == ["STOCK_INSUFICIENTE", "ok"], resultados
        assert stocks(motor)[variante_id] == 0
    verificar_stock_igual_a_movimientos(motor)


def test_una_venta_fallida_a_la_vez_que_una_buena_no_afecta_a_la_buena(
    motor, nuevo_usuario, tienda
):
    id_usuario = nuevo_usuario("v@x.com", "vendedor", "V").id

    resultados = competir(
        [
            lambda: vender_en_sesion(motor, id_usuario, [art(1, 2), art(2, 1)]),
            lambda: vender_en_sesion(motor, id_usuario, [art(1, 1), art(999, 1)]),
        ]
    )

    assert sorted(resultados) == ["NO_ENCONTRADO", "ok"]
    assert stocks(motor) == {1: 3, 2: 2}
    assert (contar(motor, "ventas"), contar(motor, "detalle_venta")) == (1, 2)
    verificar_stock_igual_a_movimientos(motor)


# ---------- Invariante CA-M6-02 con ventas mezcladas ----------


def test_stock_igual_a_movimientos_tras_ventas_compras_ajustes_y_ventas_fallidas(
    api, admin, vendedor, motor, tienda
):
    proveedor = api.post("/api/proveedores", json={"nombre": "P"}, headers=admin).json()
    vender(api, vendedor, [art(1, 2), art(2, 1)])
    vender(api, vendedor, [art(1, 9)])  # 409
    api.post(
        "/api/compras",
        json={
            "proveedor_id": proveedor["id"],
            "articulos": [{"variante_id": 1, "cantidad": 10, "costo_unitario": "9.00"}],
        },
        headers=admin,
    )
    api.post(
        "/api/inventario/ajustes",
        json={"variante_id": 2, "tipo": "dano", "cantidad": 1, "motivo": "Manchada"},
        headers=admin,
    )
    vender(api, admin, [art(2, 5)])  # 409: solo queda 1
    vender(api, admin, [art(1, 12), art(2, 1)])
    api.post(
        "/api/inventario/ajustes",
        json={"variante_id": 1, "tipo": "conteo", "stock_contado": 4, "motivo": "Conteo"},
        headers=admin,
    )

    assert stocks(motor) == {1: 4, 2: 0}
    verificar_stock_igual_a_movimientos(motor)


# ---------- La base (RN-12, RN-14, RN-19, RN-20) ----------


@pytest.fixture
def con_venta(motor, tienda):
    """Venta 1 (usuario 1) con la variante 1: 2 camisetas a 20.00, costo 9.00, sin descuento."""
    with motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO ventas (usuario_id, subtotal, descuento_total, base_imponible, "
                "itbms_pct, itbms, total) VALUES (1, 40, 0, 40, 7, 2.80, 42.80)"
            )
        )
        conexion.execute(
            text(
                "INSERT INTO detalle_venta (venta_id, variante_id, cantidad, precio_unitario, "
                "costo_unitario, importe_bruto, importe_neto) VALUES (1, 1, 2, 20, 9, 40, 40)"
            )
        )
    return motor


def insertar(tabla, base, **valores):
    columnas = {**base, **valores}
    return (
        f"INSERT INTO {tabla} ({', '.join(columnas)}) "
        f"VALUES ({', '.join(str(v) for v in columnas.values())})"
    )


def venta_sql(**valores):
    return insertar(
        "ventas",
        {
            "usuario_id": 1,
            "subtotal": 40,
            "descuento_total": 0,
            "base_imponible": 40,
            "itbms_pct": 7,
            "itbms": 2.80,
            "total": 42.80,
        },
        **valores,
    )


def detalle_sql(**valores):
    """Detalle de la variante 2 (precio 25, costo 18, 2 unidades) en la venta 1."""
    return insertar(
        "detalle_venta",
        {
            "venta_id": 1,
            "variante_id": 2,
            "cantidad": 2,
            "precio_unitario": 25,
            "costo_unitario": 18,
            "importe_bruto": 50,
            "importe_neto": 50,
        },
        **valores,
    )


@pytest.mark.parametrize(
    "sql",
    [
        venta_sql(subtotal=-1, base_imponible=-1, total=1.80),
        venta_sql(descuento_total=-1, base_imponible=41, total=43.80),
        venta_sql(base_imponible=39),  # base distinta de subtotal - descuento_total
        venta_sql(total=42),  # total distinto de base + itbms
        venta_sql(itbms_pct=-1),
        venta_sql(itbms=-1, total=39),
        venta_sql(usuario_id=999),
        venta_sql(itbms_pct=1000),  # no cabe en NUMERIC(5,2)
        venta_sql(subtotal=10000000000, base_imponible=10000000000, total=10000000002.80),
        "INSERT INTO ventas (usuario_id, subtotal) VALUES (1, 0)",  # faltan columnas obligatorias
        detalle_sql(variante_id=1),  # la variante ya está en la venta
        detalle_sql(cantidad=0, importe_bruto=0, importe_neto=0),
        detalle_sql(cantidad=-1, importe_bruto=-25, importe_neto=-25),
        detalle_sql(precio_unitario=-25, importe_bruto=-50, importe_neto=-50),
        detalle_sql(costo_unitario=-1),
        detalle_sql(importe_bruto=49),  # distinto de precio x cantidad
        detalle_sql(importe_neto=49),  # distinto de bruto - descuento
        detalle_sql(descuento_pct=-1),
        detalle_sql(descuento_pct=100.01),
        detalle_sql(descuento_monto=-1, importe_neto=51, promocion_id=4),
        # RN-14: un descuento sin promoción (descuento manual)
        detalle_sql(descuento_monto=5, importe_neto=45),
        # RN-19: el neto no puede quedar por debajo del costo (50 - 20 = 30 < 18 x 2)
        detalle_sql(descuento_monto=20, importe_neto=30, promocion_id=4, descuento_pct=40),
        detalle_sql(venta_id=999),
        detalle_sql(variante_id=999),
        "DELETE FROM ventas WHERE id = 1",  # tiene detalle
        "DELETE FROM variantes WHERE id = 1",
        "DELETE FROM usuarios WHERE id = 1",
        # `venta` con una venta que no existe: desde la migración 0005 la base lo rechaza
        "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad, "
        "stock_resultante, motivo, venta_id) VALUES (1, 1, 'venta', -1, 4, 'Venta #9', 999)",
        # RN-20: `venta` sin `venta_id` y `entrada_compra` con `venta_id`
        "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad, "
        "stock_resultante, motivo) VALUES (1, 1, 'venta', -1, 4, 'Venta')",
        "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad, "
        "stock_resultante, motivo, venta_id) VALUES (1, 1, 'entrada_compra', 1, 6, 'Compra', 1)",
    ],
)
def test_la_base_rechaza_lo_que_las_reglas_prohiben(con_venta, sql):
    with pytest.raises((IntegrityError, DataError)), con_venta.begin() as conexion:
        conexion.execute(text(sql))


def test_la_base_acepta_el_descuento_con_promocion_justo_en_el_piso_de_costo(con_venta):
    # Ejemplo C: 50.00 - 14.00 = 36.00 = costo 18.00 x 2. `promocion_id` aún no tiene clave foránea.
    sql = detalle_sql(descuento_monto=14, importe_neto=36, promocion_id=4, descuento_pct=40)
    with con_venta.begin() as conexion:
        conexion.execute(text(sql))
        fila = conexion.execute(
            text("SELECT importe_neto, descuento_limitado FROM detalle_venta WHERE variante_id = 2")
        ).one()
    assert tuple(fila) == (36, False)


def test_la_base_pone_descuento_cero_y_no_limitado_por_defecto(con_venta):
    with con_venta.connect() as conexion:
        fila = conexion.execute(
            text(
                "SELECT descuento_pct, descuento_monto, descuento_limitado, promocion_id "
                "FROM detalle_venta"
            )
        ).one()
    assert tuple(fila) == (0, 0, False, None)


def test_la_base_acepta_un_movimiento_de_venta_con_venta_real(con_venta):
    with con_venta.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad, "
                "stock_resultante, motivo, venta_id) "
                "VALUES (1, 1, 'venta', -1, 4, 'Venta #1', 1)"
            )
        )


def test_no_se_puede_borrar_una_venta_que_origino_movimientos(api, admin, motor, tienda):
    venta_creada = vender(api, admin, [art(1)]).json()
    with motor.begin() as conexion:
        conexion.execute(text("DELETE FROM detalle_venta"))

    with pytest.raises(IntegrityError), motor.begin() as conexion:
        conexion.execute(text("DELETE FROM ventas WHERE id = :id"), {"id": venta_creada["id"]})
