"""Devoluciones (issue #9): CA-M4-09 a CA-M4-13, CA-M4-15 y CA-M2-06; todo o nada, concurrencia,
validación, permisos y la base."""

import random
import re
import threading
import time
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.errores import ErrorApi
from app.models import Usuario
from app.schemas.comun import ID_MAXIMO
from app.schemas.devoluciones import DevolucionCrear
from app.services import devoluciones, inventario
from app.services.devoluciones import LineaVendida, base_acumulada, calcular_reembolso
from tests.conftest import verificar_stock_igual_a_movimientos
from tests.test_catalogo_productos import contar_selects
from tests.test_ventas import (
    art,
    camisetas_10,
    competir,
    contar,
    stocks,
    vender,
    vender_en_sesion,
)

RUTA = "/api/devoluciones"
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


# ---------- Ayudas ----------


def linea(detalle_venta_id, cantidad=1):
    return {"detalle_venta_id": detalle_venta_id, "cantidad": cantidad}


def cuerpo(venta_id, articulos, motivo="Talla equivocada", **extra):
    return {
        "venta_id": venta_id,
        "motivo": motivo,
        "prendas_en_buen_estado": True,
        "articulos": articulos,
        **extra,
    }


def devolver(api, cabecera, venta_id, articulos, **extra):
    return api.post(RUTA, json=cuerpo(venta_id, articulos, **extra), headers=cabecera)


def estado(motor):
    """Todo lo que una devolución podría tocar: para comprobar que no cambió."""
    with motor.connect() as conexion:
        return {
            tabla: conexion.execute(text(f"SELECT * FROM {tabla} ORDER BY id")).all()
            for tabla in (
                "devoluciones",
                "detalle_devolucion",
                "movimientos_inventario",
                "variantes",
                "detalle_venta",
                "ventas",
            )
        }


@pytest.fixture
def venta_a(api, admin, tienda, crear_promocion):
    """Ejemplo A de RN-12: 2 camisetas (promoción del 10 %) y 1 jean. Total 87.21.

    Líneas: 1 = camisetas (neto 36.00), 2 = jean (neto 45.50). Stock: camiseta 3, jean 2.
    """
    camisetas_10(crear_promocion, tienda)
    respuesta = vender(api, admin, [art(1, 2), art(2, 1)])
    assert respuesta.status_code == 201, respuesta.text
    venta = respuesta.json()
    assert venta["total"] == "87.21"
    return venta


def medio_arriba(valor: Fraction) -> Decimal:
    """Oráculo independiente: redondeo half up a 2 decimales con fracciones exactas."""
    return D(((valor * 100) + Fraction(1, 2)).__floor__()) / 100


# ---------- RN-15: el cálculo, sin base de datos ----------


def lineas_ejemplo_a(camisetas_devueltas=0, base_camisetas="0.00"):
    return [
        LineaVendida(1, 2, D("36.00"), camisetas_devueltas, D(base_camisetas)),
        LineaVendida(2, 1, D("45.50"), 0, D("0.00")),
    ]


def test_ejemplo_b_de_rn_15_la_primera_devolucion_y_la_segunda():
    primera = calcular_reembolso(lineas_ejemplo_a(), {1: 1}, D("7.00"), D("0.00"))
    segunda = calcular_reembolso(
        lineas_ejemplo_a(1, "18.00"), {1: 1, 2: 1}, D("7.00"), primera.monto_itbms
    )

    assert (primera.monto_base, primera.monto_itbms, primera.monto_reembolso) == (
        D("18.00"),
        D("1.26"),
        D("19.26"),
    )
    assert (segunda.monto_base, segunda.monto_itbms, segunda.monto_reembolso) == (
        D("63.50"),
        D("4.45"),
        D("67.95"),
    )
    assert segunda.base_por_linea == {1: D("18.00"), 2: D("45.50")}
    assert primera.monto_reembolso + segunda.monto_reembolso == D("87.21")


def test_la_base_acumulada_redondea_half_up_y_no_a_la_par():
    assert base_acumulada(D("0.05"), 1, 2) == D("0.03")  # 0.025 -> 0.03 (no 0.02)
    assert base_acumulada(D("0.15"), 1, 2) == D("0.08")  # 0.075 -> 0.08
    assert base_acumulada(D("10.00"), 1, 3) == D("3.33")
    assert base_acumulada(D("10.00"), 2, 3) == D("6.67")
    assert base_acumulada(D("10.00"), 3, 3) == D("10.00")


def test_la_base_acumulada_no_pierde_precision_con_los_valores_maximos():
    neto, vendida = D("9999999999.99"), 2_147_483_647

    assert base_acumulada(neto, vendida, vendida) == neto
    assert base_acumulada(neto, vendida - 1, vendida) == medio_arriba(
        Fraction(neto) * (vendida - 1) / vendida
    )


def test_el_calculo_conserva_decimal_y_no_usa_float():
    resultado = calcular_reembolso(lineas_ejemplo_a(), {1: 1}, D("7.00"), D("0.00"))

    for valor in (resultado.monto_base, resultado.monto_itbms, resultado.monto_reembolso):
        assert isinstance(valor, Decimal)
        assert valor == valor.quantize(D("0.01"))


def test_el_oraculo_de_fracciones_coincide_con_decimal_half_up():
    for numerador, denominador in ((1, 8), (3, 8), (5, 8), (1, 3), (2, 3), (1005, 1000)):
        exacto = D(numerador) / D(denominador)
        assert medio_arriba(Fraction(numerador, denominador)) == exacto.quantize(
            D("0.01"), rounding=ROUND_HALF_UP
        )


def test_devoluciones_sucesivas_al_azar_suman_exactamente_el_total_de_la_venta():
    azar = random.Random(2026)
    for _ in range(400):
        itbms_pct = D(azar.choice(["7.00", "0.00", "10.00", "12.50", "0.01", "100.00"]))
        vendidas = [azar.randint(1, 9) for _ in range(azar.randint(1, 6))]
        netos = [D(azar.randint(1, 500_000)) / 100 for _ in vendidas]  # cualquier centavo
        venta_base = sum(netos, D(0))
        venta_itbms = (venta_base * itbms_pct / 100).quantize(D("0.01"), rounding=ROUND_HALF_UP)
        pendientes = dict(enumerate(vendidas))
        devuelto = dict.fromkeys(pendientes, 0)
        base_pagada = dict.fromkeys(pendientes, D(0))
        itbms_pagado = D(0)
        total_reembolsado = D(0)
        while any(pendientes.values()):
            con_saldo = [i for i, n in pendientes.items() if n > 0]
            elegidas = azar.sample(con_saldo, k=azar.randint(1, len(con_saldo)))
            pedido = {i: azar.randint(1, pendientes[i]) for i in elegidas}
            lineas = [
                LineaVendida(i, vendidas[i], netos[i], devuelto[i], base_pagada[i])
                for i in range(len(vendidas))
            ]
            r = calcular_reembolso(lineas, pedido, itbms_pct, itbms_pagado)

            # Contra el oráculo: acumulado redondeado menos lo ya reembolsado.
            for i, cantidad in pedido.items():
                esperado = medio_arriba(Fraction(netos[i]) * (devuelto[i] + cantidad) / vendidas[i])
                assert r.base_por_linea[i] == esperado - base_pagada[i]
            assert r.monto_base >= 0 and r.monto_itbms >= 0
            assert r.monto_reembolso == r.monto_base + r.monto_itbms
            for i, cantidad in pedido.items():
                devuelto[i] += cantidad
                pendientes[i] -= cantidad
                base_pagada[i] += r.base_por_linea[i]
            itbms_pagado += r.monto_itbms
            total_reembolsado += r.monto_reembolso

        assert base_pagada == dict(enumerate(netos))  # cada línea recupera su neto exacto
        assert itbms_pagado == venta_itbms
        assert total_reembolsado == venta_base + venta_itbms  # el total de la venta, al centavo


# ---------- CA-M4-10 y CA-M4-11: ejemplo B ----------


def test_ca_m4_10_devolver_una_camiseta_del_ejemplo_a_reembolsa_19_26_y_repone_stock(
    api, admin, motor, venta_a
):
    assert stocks(motor) == {1: 3, 2: 2}
    camisetas = venta_a["articulos"][0]["id"]

    respuesta = devolver(api, admin, venta_a["id"], [linea(camisetas)])

    assert respuesta.status_code == 201, respuesta.text
    creada = respuesta.json()
    assert re.fullmatch(FECHA, creada["fecha"])
    assert creada == {
        "id": 1,
        "venta_id": venta_a["id"],
        "fecha": creada["fecha"],
        "usuario": {"id": 1, "nombre": "Admin"},
        "motivo": "Talla equivocada",
        "monto_base": "18.00",
        "monto_itbms": "1.26",
        "monto_reembolso": "19.26",
        "articulos": [
            {
                "detalle_venta_id": camisetas,
                "variante_id": 1,
                "sku": "CAM-M-AZU",
                "cantidad": 1,
                "monto_base": "18.00",
            }
        ],
    }
    assert stocks(motor) == {1: 4, 2: 2}  # +1 camiseta; el jean no se tocó
    verificar_stock_igual_a_movimientos(motor)


def test_ca_m4_11_la_segunda_devolucion_completa_la_venta_y_suma_exactamente_el_total(
    api, admin, motor, venta_a
):
    camisetas, jean = (a["id"] for a in venta_a["articulos"])
    primera = devolver(api, admin, venta_a["id"], [linea(camisetas)]).json()

    segunda = devolver(api, admin, venta_a["id"], [linea(camisetas), linea(jean)])

    assert segunda.status_code == 201, segunda.text
    cuerpo_segunda = segunda.json()
    assert (
        cuerpo_segunda["monto_base"],
        cuerpo_segunda["monto_itbms"],
        cuerpo_segunda["monto_reembolso"],
    ) == ("63.50", "4.45", "67.95")
    assert [a["monto_base"] for a in cuerpo_segunda["articulos"]] == ["18.00", "45.50"]
    suma = D(primera["monto_reembolso"]) + D(cuerpo_segunda["monto_reembolso"])
    assert suma == D(venta_a["total"]) == D("87.21")
    assert stocks(motor) == {1: 5, 2: 3}  # todo volvió al stock
    verificar_stock_igual_a_movimientos(motor)


def test_devolver_toda_la_venta_de_una_vez_reembolsa_el_total(api, admin, venta_a):
    todo = [linea(a["id"], a["cantidad"]) for a in venta_a["articulos"]]

    respuesta = devolver(api, admin, venta_a["id"], todo)

    assert respuesta.status_code == 201
    total = respuesta.json()
    assert (total["monto_base"], total["monto_itbms"]) == ("81.50", "5.71")
    assert total["monto_reembolso"] == venta_a["total"] == "87.21"


def test_el_reembolso_usa_los_valores_congelados_aunque_cambie_el_catalogo(api, admin, venta_a):
    api.patch(
        "/api/productos/1", json={"precio_venta": "99.00", "precio_costo": "50.00"}, headers=admin
    )
    api.patch("/api/promociones/1", json={"descuento_pct": "50.00"}, headers=admin)

    respuesta = devolver(api, admin, venta_a["id"], [linea(venta_a["articulos"][0]["id"])])

    assert respuesta.json()["monto_reembolso"] == "19.26"


def test_la_devolucion_usa_la_tasa_de_itbms_de_la_venta_y_no_la_actual(
    api, admin, venta_a, monkeypatch
):
    from app.config import get_settings

    monkeypatch.setenv("ITBMS_PCT", "20.00")
    get_settings.cache_clear()
    try:
        respuesta = devolver(api, admin, venta_a["id"], [linea(venta_a["articulos"][0]["id"])])
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()

    assert respuesta.json()["monto_itbms"] == "1.26"


def test_un_producto_inactivo_admite_devolucion(api, admin, motor, venta_a):
    api.patch("/api/productos/1", json={"activo": False}, headers=admin)

    respuesta = devolver(api, admin, venta_a["id"], [linea(venta_a["articulos"][0]["id"])])

    assert respuesta.status_code == 201
    assert stocks(motor)[1] == 4


def test_una_venta_sin_promocion_devuelve_el_precio_pagado_mas_itbms(api, admin, tienda):
    venta = vender(api, admin, [art(2, 3)]).json()  # 3 jeans a 45.50: neto 136.50
    detalle = venta["articulos"][0]["id"]

    uno = devolver(api, admin, venta["id"], [linea(detalle, 1)]).json()
    dos = devolver(api, admin, venta["id"], [linea(detalle, 2)]).json()

    assert (uno["monto_base"], uno["monto_itbms"], uno["monto_reembolso"]) == (
        "45.50",
        "3.19",  # 45.50 x 0.07 = 3.185
        "48.69",
    )
    assert D(uno["monto_reembolso"]) + D(dos["monto_reembolso"]) == D(venta["total"])


# ---------- Descuento limitado y promociones ----------


@pytest.fixture
def chaqueta(crear_producto, crear_variante, crear_categoria, crear_promocion):
    """Variante 1: precio 25.00, costo 18.00, con una promoción del 40 % que se limita al costo."""
    categoria = crear_categoria("Chaquetas")
    producto = crear_producto(
        "Chaqueta", categoria_id=categoria["id"], costo="18.00", venta="25.00"
    )
    crear_variante(producto["id"], sku="CHA-1", stock_inicial=5)
    crear_promocion("Fuerte", "40.00", categoria_id=categoria["id"])


def test_una_venta_con_descuento_limitado_se_reembolsa_sobre_lo_realmente_pagado(
    api, admin, chaqueta
):
    """Ejemplo C de RN-12: bruto 50.00, descuento limitado a 14.00, neto 36.00, total 38.52."""
    venta = vender(api, admin, [art(1, 2)]).json()
    assert venta["articulos"][0]["descuento_limitado"] is True
    assert venta["total"] == "38.52"
    detalle = venta["articulos"][0]["id"]

    uno = devolver(api, admin, venta["id"], [linea(detalle)]).json()
    dos = devolver(api, admin, venta["id"], [linea(detalle)]).json()

    for devolucion in (uno, dos):
        assert (
            devolucion["monto_base"],
            devolucion["monto_itbms"],
            devolucion["monto_reembolso"],
        ) == ("18.00", "1.26", "19.26")
    assert D(uno["monto_reembolso"]) + D(dos["monto_reembolso"]) == D("38.52")


def test_el_reembolso_con_promocion_de_porcentaje_con_decimales_cuadra_con_el_total(
    api, admin, crear_producto, crear_variante, crear_categoria, crear_promocion
):
    categoria = crear_categoria("Mixta")
    producto = crear_producto("Camisa", categoria_id=categoria["id"], costo="0.00", venta="19.99")
    crear_variante(producto["id"], sku="CAMI-1", stock_inicial=20)
    crear_promocion("Rara", "33.33", categoria_id=categoria["id"])
    venta = vender(api, admin, [art(1, 7)]).json()
    detalle = venta["articulos"][0]["id"]

    reembolsos = [
        D(devolver(api, admin, venta["id"], [linea(detalle, n)]).json()["monto_reembolso"])
        for n in (3, 1, 2, 1)
    ]

    assert sum(reembolsos) == D(venta["total"])


PRECIOS_Y_COSTOS = [
    ("19.99", "0.00"),
    ("0.07", "0.00"),
    ("33.33", "30.00"),  # el 33.33 % se limita al piso de costo
    ("7.77", "7.00"),
    ("123.45", "100.00"),
    ("0.99", "0.50"),
]


def test_muchas_ventas_y_devoluciones_parciales_suman_exactamente_el_total_por_la_api(
    api, admin, vendedor, motor, crear_producto, crear_variante, crear_categoria, crear_promocion
):
    azar = random.Random(14122026)
    categoria = crear_categoria("Mixta")
    crear_promocion("Rara", "33.33", categoria_id=categoria["id"])
    for n, (precio, costo) in enumerate(PRECIOS_Y_COSTOS, start=1):
        producto = crear_producto(
            f"Prenda {n}", categoria_id=categoria["id"], costo=costo, venta=precio
        )
        crear_variante(producto["id"], sku=f"P-{n}", talla=str(n), stock_inicial=1000)

    for _ in range(12):
        elegidas = azar.sample(range(1, 7), k=azar.randint(1, 6))
        venta = vender(api, admin, [art(v, azar.randint(1, 9)) for v in elegidas]).json()
        vendidas = {a["id"]: a["cantidad"] for a in venta["articulos"]}
        pendientes = dict(vendidas)
        neto = {a["id"]: D(a["importe_neto"]) for a in venta["articulos"]}
        devuelto = dict.fromkeys(vendidas, 0)
        base_pagada = dict.fromkeys(vendidas, D(0))
        recibidas = []
        while any(pendientes.values()):
            con_saldo = [i for i, n in pendientes.items() if n]
            elegidos = azar.sample(con_saldo, k=azar.randint(1, len(con_saldo)))
            pedido = {i: azar.randint(1, pendientes[i]) for i in elegidos}
            quien = azar.choice([admin, vendedor])
            respuesta = devolver(api, quien, venta["id"], [linea(i, n) for i, n in pedido.items()])
            assert respuesta.status_code == 201, respuesta.text
            recibida = respuesta.json()
            recibidas.append(recibida)
            for item in recibida["articulos"]:
                i = item["detalle_venta_id"]
                acumulado = Fraction(neto[i]) * (devuelto[i] + item["cantidad"]) / vendidas[i]
                assert D(item["monto_base"]) == medio_arriba(acumulado) - base_pagada[i]
                devuelto[i] += item["cantidad"]
                base_pagada[i] += D(item["monto_base"])
                pendientes[i] -= item["cantidad"]
            assert D(recibida["monto_reembolso"]) == D(recibida["monto_base"]) + D(
                recibida["monto_itbms"]
            )

        assert base_pagada == neto
        assert sum(D(r["monto_itbms"]) for r in recibidas) == D(venta["itbms"])
        assert sum(D(r["monto_reembolso"]) for r in recibidas) == D(venta["total"])
        listadas = api.get(f"{RUTA}?venta_id={venta['id']}", headers=admin).json()
        assert sum(D(r["monto_reembolso"]) for r in listadas["items"]) == D(venta["total"])
        # Ya no queda nada por devolver.
        assert devolver(api, admin, venta["id"], [linea(next(iter(vendidas)))]).status_code == 409

    assert stocks(motor) == dict.fromkeys(range(1, 7), 1000)
    verificar_stock_igual_a_movimientos(motor)


# ---------- CA-M4-09: no se devuelve más de lo vendido ----------


def test_ca_m4_09_no_se_devuelve_mas_de_lo_vendido_y_no_se_guarda_nada(api, admin, motor, venta_a):
    camisetas = venta_a["articulos"][0]["id"]
    assert devolver(api, admin, venta_a["id"], [linea(camisetas)]).status_code == 201
    antes = estado(motor)

    respuesta = devolver(api, admin, venta_a["id"], [linea(camisetas, 2)])

    assert (respuesta.status_code, codigo(respuesta)) == (409, "DEVOLUCION_EXCEDE_VENDIDO")
    assert respuesta.json()["error"]["detalle"] == [
        {"detalle_venta_id": camisetas, "vendido": 2, "ya_devuelto": 1, "solicitado": 2}
    ]
    assert estado(motor) == antes
    assert (contar(motor, "devoluciones"), contar(motor, "detalle_devolucion")) == (1, 1)


def test_pedir_mas_de_lo_vendido_en_una_sola_devolucion_da_409(api, admin, motor, venta_a):
    antes = estado(motor)

    respuesta = devolver(api, admin, venta_a["id"], [linea(venta_a["articulos"][0]["id"], 3)])

    assert (respuesta.status_code, codigo(respuesta)) == (409, "DEVOLUCION_EXCEDE_VENDIDO")
    assert estado(motor) == antes


def test_el_409_lista_todos_los_articulos_que_exceden_y_no_devuelve_ninguno(
    api, admin, motor, venta_a
):
    camisetas, jean = (a["id"] for a in venta_a["articulos"])
    antes = estado(motor)

    respuesta = devolver(api, admin, venta_a["id"], [linea(jean, 2), linea(camisetas, 3)])

    assert codigo(respuesta) == "DEVOLUCION_EXCEDE_VENDIDO"
    assert respuesta.json()["error"]["detalle"] == [
        {"detalle_venta_id": camisetas, "vendido": 2, "ya_devuelto": 0, "solicitado": 3},
        {"detalle_venta_id": jean, "vendido": 1, "ya_devuelto": 0, "solicitado": 2},
    ]
    assert estado(motor) == antes


def test_una_cantidad_enorme_da_409_y_no_422(api, admin, venta_a):
    respuesta = devolver(api, admin, venta_a["id"], [linea(1, ID_MAXIMO)])

    assert (respuesta.status_code, codigo(respuesta)) == (409, "DEVOLUCION_EXCEDE_VENDIDO")


def test_devolver_justo_lo_vendido_se_acepta_y_la_siguiente_se_rechaza(api, admin, venta_a):
    jean = venta_a["articulos"][1]["id"]

    assert devolver(api, admin, venta_a["id"], [linea(jean)]).status_code == 201
    segunda = devolver(api, admin, venta_a["id"], [linea(jean)])

    assert (segunda.status_code, codigo(segunda)) == (409, "DEVOLUCION_EXCEDE_VENDIDO")
    assert segunda.json()["error"]["detalle"][0]["ya_devuelto"] == 1


def test_un_exceso_en_un_articulo_no_deja_pasar_al_otro_aunque_sea_valido(
    api, admin, motor, venta_a
):
    camisetas, jean = (a["id"] for a in venta_a["articulos"])
    antes = estado(motor)

    respuesta = devolver(api, admin, venta_a["id"], [linea(jean), linea(camisetas, 5)])

    assert codigo(respuesta) == "DEVOLUCION_EXCEDE_VENDIDO"
    assert estado(motor) == antes


# ---------- Artículos que no corresponden, repetidos y 404 ----------


def test_un_articulo_de_otra_venta_da_422_y_no_guarda_nada(api, admin, motor, venta_a):
    otra = vender(api, admin, [art(1)]).json()
    ajeno = otra["articulos"][0]["id"]
    antes = estado(motor)

    for articulos in ([linea(ajeno)], [linea(venta_a["articulos"][0]["id"]), linea(ajeno)]):
        respuesta = devolver(api, admin, venta_a["id"], articulos)

        assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
        assert campos(respuesta) == ["articulos"]
    assert estado(motor) == antes


def test_un_articulo_que_no_existe_da_422(api, admin, motor, venta_a):
    antes = estado(motor)

    respuesta = devolver(api, admin, venta_a["id"], [linea(999)])

    assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
    assert estado(motor) == antes


def test_un_articulo_repetido_da_422(api, admin, motor, venta_a):
    camisetas = venta_a["articulos"][0]["id"]
    antes = estado(motor)

    respuesta = devolver(api, admin, venta_a["id"], [linea(camisetas), linea(camisetas)])

    assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
    assert campos(respuesta) == ["articulos"]
    assert estado(motor) == antes


def test_una_venta_inexistente_da_404_con_detalle(api, admin, vendedor, venta_a):
    for cabecera in (admin, vendedor):
        respuesta = devolver(api, cabecera, 999, [linea(1)])

        assert (respuesta.status_code, codigo(respuesta)) == (404, "NO_ENCONTRADO")
        assert respuesta.json()["error"]["detalle"] == {"recurso": "venta", "id": 999}


def test_una_venta_con_id_fuera_del_rango_de_la_base_da_422_y_no_error_interno(api, admin, venta_a):
    respuesta = devolver(api, admin, ID_MAXIMO + 1, [linea(1)])

    assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
    assert campos(respuesta) == ["venta_id"]


def test_con_venta_inexistente_se_informa_primero_la_venta(api, admin, venta_a):
    respuesta = devolver(api, admin, 999, [linea(venta_a["articulos"][0]["id"], 99)])

    assert codigo(respuesta) == "NO_ENCONTRADO"


# ---------- CA-M4-12: movimientos con usuario y motivo ----------


def test_ca_m4_12_cada_articulo_devuelto_genera_un_movimiento_con_origen_usuario_y_motivo(
    api, admin, vendedor, venta_a
):
    camisetas, jean = (a["id"] for a in venta_a["articulos"])
    creada = devolver(
        api, vendedor, venta_a["id"], [linea(camisetas), linea(jean)], motivo="  Me quedó grande  "
    ).json()

    movimientos = api.get(f"{RUTA_MOVIMIENTOS}?tipo=devolucion", headers=admin).json()["items"]

    assert len(movimientos) == 2
    por_variante = {m["variante_id"]: m for m in movimientos}
    assert por_variante[1] == {
        "id": por_variante[1]["id"],
        "fecha": por_variante[1]["fecha"],
        "variante_id": 1,
        "sku": "CAM-M-AZU",
        "tipo": "devolucion",
        "cantidad": 1,
        "stock_resultante": 4,
        "motivo": f"Devolución #{creada['id']}: Me quedó grande",
        "usuario": {"id": 2, "nombre": "Vendedor"},
        "venta_id": None,
        "compra_id": None,
        "devolucion_id": creada["id"],
    }
    assert por_variante[2]["stock_resultante"] == 3
    assert por_variante[2]["devolucion_id"] == creada["id"]
    assert creada["motivo"] == "Me quedó grande"  # recortado


def test_el_motivo_mas_largo_cabe_en_el_movimiento(api, admin, venta_a):
    motivo = "ñ" * 150

    respuesta = devolver(api, admin, venta_a["id"], [linea(1)], motivo=motivo)

    assert respuesta.status_code == 201
    movimiento = api.get(f"{RUTA_MOVIMIENTOS}?tipo=devolucion", headers=admin).json()["items"][0]
    assert movimiento["motivo"] == f"Devolución #1: {motivo}"


# ---------- CA-M4-13 y validación del cuerpo ----------


@pytest.mark.parametrize(
    ("cambio", "campo"),
    [
        ({"prendas_en_buen_estado": False}, "prendas_en_buen_estado"),
        ({"prendas_en_buen_estado": None}, "prendas_en_buen_estado"),
        ({"prendas_en_buen_estado": "true"}, "prendas_en_buen_estado"),
        ({"prendas_en_buen_estado": 1}, "prendas_en_buen_estado"),
        ({"motivo": ""}, "motivo"),
        ({"motivo": "   \t\n "}, "motivo"),
        ({"motivo": None}, "motivo"),
        ({"motivo": "x" * 151}, "motivo"),
        ({"motivo": "con\x00nulo"}, "motivo"),
        ({"motivo": 5}, "motivo"),
        ({"articulos": []}, "articulos"),
        ({"articulos": [{"detalle_venta_id": 1, "cantidad": 1}] * 201}, "articulos"),
        ({"articulos": [linea(1, 0)]}, "cantidad"),
        ({"articulos": [linea(1, -1)]}, "cantidad"),
        ({"articulos": [linea(1, 1.5)]}, "cantidad"),
        ({"articulos": [linea(1, "1")]}, "cantidad"),
        ({"articulos": [linea(0)]}, "detalle_venta_id"),
        ({"articulos": [linea(ID_MAXIMO + 1)]}, "detalle_venta_id"),
        ({"articulos": [{"detalle_venta_id": 1}]}, "cantidad"),
        ({"articulos": [{"cantidad": 1}]}, "detalle_venta_id"),
        ({"articulos": [{**linea(1), "monto_base": "1.00"}]}, "monto_base"),
        ({"articulos": "uno"}, "articulos"),
        ({"venta_id": 0}, "venta_id"),
        ({"venta_id": "1"}, "venta_id"),
        ({"venta_id": 1.0}, "venta_id"),
        ({"venta_id": True}, "venta_id"),
        ({"monto_reembolso": "1.00"}, "monto_reembolso"),
        ({"usuario_id": 1}, "usuario_id"),
        ({"precio": "1.00"}, "precio"),
    ],
)
def test_un_cuerpo_invalido_da_422_con_el_campo_y_no_cambia_nada(
    api, admin, vendedor, motor, venta_a, cambio, campo
):
    antes = estado(motor)
    base = cuerpo(venta_a["id"], [linea(venta_a["articulos"][0]["id"])])

    for cabecera in (admin, vendedor):
        respuesta = api.post(RUTA, json={**base, **cambio}, headers=cabecera)

        assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
        assert any(campo in c for c in campos(respuesta)), respuesta.text
    assert estado(motor) == antes


@pytest.mark.parametrize("faltante", ["venta_id", "motivo", "prendas_en_buen_estado", "articulos"])
def test_ca_m4_13_falta_un_campo_obligatorio_da_422_y_no_cambia_nada(
    api, admin, motor, venta_a, faltante
):
    antes = estado(motor)
    base = cuerpo(venta_a["id"], [linea(venta_a["articulos"][0]["id"])])
    del base[faltante]

    respuesta = api.post(RUTA, json=base, headers=admin)

    assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
    assert campos(respuesta) == [faltante]
    assert estado(motor) == antes


def test_ca_m4_13_una_prenda_danada_no_crea_devolucion_movimiento_ni_reembolso(
    api, admin, motor, venta_a
):
    antes = estado(motor)

    respuesta = devolver(api, admin, venta_a["id"], [linea(1)], prendas_en_buen_estado=False)

    assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
    assert (contar(motor, "devoluciones"), contar(motor, "detalle_devolucion")) == (0, 0)
    assert estado(motor) == antes
    assert stocks(motor) == {1: 3, 2: 2}


def test_exactamente_200_articulos_pasan_la_validacion_del_cuerpo(api, admin, venta_a):
    respuesta = devolver(api, admin, venta_a["id"], [linea(i) for i in range(1, 201)])

    # No es el límite del cuerpo: son artículos que no pertenecen a la venta.
    assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
    assert campos(respuesta) == ["articulos"]


def test_un_cuerpo_que_no_es_un_objeto_o_no_es_json_da_422(api, admin, motor, venta_a):
    for contenido in ("[]", "null", "5", '"x"', "no es json", ""):
        respuesta = api.post(
            RUTA, content=contenido, headers={**admin, "Content-Type": "application/json"}
        )
        assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
    assert contar(motor, "devoluciones") == 0


def test_un_motivo_con_sustituto_suelto_da_422(api, admin, motor, venta_a):
    antes = estado(motor)

    respuesta = api.post(
        RUTA,
        content=(
            f'{{"venta_id": {venta_a["id"]}, "motivo": "\\ud800", "prendas_en_buen_estado": true,'
            ' "articulos": [{"detalle_venta_id": 1, "cantidad": 1}]}'
        ),
        headers={**admin, "Content-Type": "application/json"},
    )

    assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
    assert estado(motor) == antes


def test_un_422_no_repite_los_valores_enviados(api, admin, venta_a):
    respuesta = devolver(api, admin, venta_a["id"], [linea(1)], motivo="secreto-" + "x" * 200)

    assert respuesta.status_code == 422
    assert "secreto-" not in respuesta.text


def test_un_motivo_con_caracteres_raros_pero_validos_se_acepta(api, admin, venta_a):
    motivo = "Cambio: 'talla' \"M\" 😀 ñ"

    respuesta = devolver(api, admin, venta_a["id"], [linea(1)], motivo=motivo)

    assert respuesta.status_code == 201
    assert respuesta.json()["motivo"] == motivo


# ---------- Permisos y CA-M2-06 ----------


def test_administrador_y_vendedor_pueden_devolver_listar_y_obtener(api, admin, vendedor, venta_a):
    uno = devolver(api, admin, venta_a["id"], [linea(1)])
    dos = devolver(api, vendedor, venta_a["id"], [linea(2)])

    assert (uno.status_code, dos.status_code) == (201, 201)
    assert uno.json()["usuario"]["nombre"] == "Admin"
    assert dos.json()["usuario"]["nombre"] == "Vendedor"
    for cabecera in (admin, vendedor):
        assert api.get(RUTA, headers=cabecera).json()["total"] == 2
        assert api.get(f"{RUTA}/1", headers=cabecera).status_code == 200


def test_sin_token_o_con_token_malo_da_401_en_todas_las_rutas(api, venta_a):
    sin_token = [api.get(RUTA), api.get(f"{RUTA}/1"), api.post(RUTA, json={})]
    malo = {"Authorization": "Bearer basura"}
    con_malo = [api.get(RUTA, headers=malo), api.post(RUTA, json={}, headers=malo)]

    for respuesta in sin_token:
        assert respuesta.status_code == 401
        assert codigo(respuesta) == "NO_AUTENTICADO"
    for respuesta in con_malo:
        assert respuesta.status_code == 401
        assert codigo(respuesta) == "TOKEN_INVALIDO"


def test_un_usuario_desactivado_no_puede_devolver(api, motor, nuevo_usuario, cabecera, venta_a):
    usuario = nuevo_usuario("baja@x.com", "vendedor", "Baja")
    with motor.begin() as conexion:
        conexion.execute(
            text("UPDATE usuarios SET activo = false WHERE id = :id"), {"id": usuario.id}
        )

    respuesta = devolver(api, cabecera(usuario), venta_a["id"], [linea(1)])

    assert (respuesta.status_code, codigo(respuesta)) == (403, "USUARIO_INACTIVO")
    assert contar(motor, "devoluciones") == 0


def test_ca_m2_06_el_vendedor_nunca_recibe_costos_en_devoluciones_ni_en_ventas(
    api, admin, vendedor, chaqueta
):
    venta = vender(api, vendedor, [art(1, 2)]).json()  # descuento limitado al costo
    detalle = venta["articulos"][0]["id"]
    respuestas = [
        devolver(api, vendedor, venta["id"], [linea(detalle)]),  # 201
        devolver(api, vendedor, venta["id"], [linea(detalle, 5)]),  # 409
        devolver(api, vendedor, venta["id"], [linea(detalle)], motivo=""),  # 422
        devolver(api, vendedor, 999, [linea(1)]),  # 404
        api.get(RUTA, headers=vendedor),
        api.get(f"{RUTA}?venta_id={venta['id']}", headers=vendedor),
        api.get(f"{RUTA}/1", headers=vendedor),
        api.get(f"{RUTA}/999", headers=vendedor),
        api.get(f"/api/ventas/{venta['id']}", headers=vendedor),
    ]

    assert [r.status_code for r in respuestas] == [201, 409, 422, 404, 200, 200, 200, 404, 200]
    for respuesta in respuestas:
        sin_costos(respuesta.text)
    # Una devolución no lleva costos para nadie: solo montos de reembolso.
    sin_costos(api.get(f"{RUTA}/1", headers=admin).text)


def test_el_vendedor_ve_la_misma_devolucion_que_el_administrador(api, admin, vendedor, venta_a):
    creada = devolver(api, admin, venta_a["id"], [linea(1)]).json()

    assert api.get(f"{RUTA}/{creada['id']}", headers=vendedor).json() == creada
    assert api.get(f"{RUTA}/{creada['id']}", headers=admin).json() == creada


# ---------- Consultas ----------


def test_obtener_devuelve_lo_mismo_que_el_post_y_el_listado_va_sin_articulos(api, admin, venta_a):
    creada = devolver(api, admin, venta_a["id"], [linea(1), linea(2)]).json()

    assert api.get(f"{RUTA}/{creada['id']}", headers=admin).json() == creada
    fila = api.get(RUTA, headers=admin).json()["items"][0]
    assert "articulos" not in fila
    assert fila == {k: v for k, v in creada.items() if k != "articulos"}


def test_los_articulos_salen_en_el_orden_de_la_linea_de_venta_guardada(api, admin, venta_a):
    camisetas, jean = (a["id"] for a in venta_a["articulos"])

    creada = devolver(api, admin, venta_a["id"], [linea(jean), linea(camisetas)]).json()

    # Se guardan en el orden enviado (jean primero) y así salen del POST y del GET.
    assert [a["detalle_venta_id"] for a in creada["articulos"]] == [jean, camisetas]
    assert api.get(f"{RUTA}/{creada['id']}", headers=admin).json() == creada


def test_el_listado_filtra_por_venta_ordena_y_pagina(api, admin, tienda):
    primera = vender(api, admin, [art(1, 3)]).json()
    segunda = vender(api, admin, [art(2, 3)]).json()
    for venta, veces in ((primera, 2), (segunda, 3), (primera, 1)):
        for _ in range(veces):
            devolver(api, admin, venta["id"], [linea(venta["articulos"][0]["id"])])

    todas = api.get(RUTA, headers=admin).json()
    de_primera = api.get(f"{RUTA}?venta_id={primera['id']}", headers=admin).json()
    de_segunda = api.get(f"{RUTA}?venta_id={segunda['id']}", headers=admin).json()

    ids = [d["id"] for d in todas["items"]]
    assert ids == sorted(ids, reverse=True)
    assert todas["total"] == len(ids) == 6
    assert (de_primera["total"], de_segunda["total"]) == (3, 3)
    assert {d["venta_id"] for d in de_primera["items"]} == {primera["id"]}
    assert {d["venta_id"] for d in de_segunda["items"]} == {segunda["id"]}
    pagina = api.get(f"{RUTA}?tamano=2&pagina=2", headers=admin).json()
    assert (pagina["pagina"], pagina["tamano"], pagina["total"]) == (2, 2, 6)
    assert [d["id"] for d in pagina["items"]] == ids[2:4]
    assert api.get(f"{RUTA}?venta_id=999", headers=admin).json() == {
        "items": [],
        "total": 0,
        "pagina": 1,
        "tamano": 20,
    }


@pytest.mark.parametrize(
    "consulta",
    [
        "venta_id=0",
        "venta_id=abc",
        f"venta_id={ID_MAXIMO + 1}",
        "pagina=0",
        "tamano=0",
        "tamano=101",
    ],
)
def test_filtros_invalidos_dan_422(api, admin, consulta):
    respuesta = api.get(f"{RUTA}?{consulta}", headers=admin)

    assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")


def test_sin_devoluciones_el_listado_esta_vacio(api, admin, venta_a):
    assert api.get(RUTA, headers=admin).json()["items"] == []


def test_obtener_una_devolucion_inexistente_da_404_con_detalle(api, admin, vendedor):
    for cabecera in (admin, vendedor):
        for numero in (999, ID_MAXIMO + 1):
            respuesta = api.get(f"{RUTA}/{numero}", headers=cabecera)
            assert (respuesta.status_code, codigo(respuesta)) == (404, "NO_ENCONTRADO")
            assert respuesta.json()["error"]["detalle"] == {"recurso": "devolucion", "id": numero}


def test_un_id_que_no_es_numero_da_422(api, admin):
    assert api.get(f"{RUTA}/abc", headers=admin).status_code == 422


def test_no_hay_rutas_para_editar_ni_borrar_devoluciones(api, admin, venta_a):
    devolver(api, admin, venta_a["id"], [linea(1)])

    for metodo in (api.put, api.patch, api.delete):
        respuesta = metodo(f"{RUTA}/1", headers=admin)
        assert (respuesta.status_code, codigo(respuesta)) == (405, "METODO_NO_PERMITIDO")
        assert metodo(RUTA, headers=admin).status_code == 405


# ---------- CA-M4-15: cantidad_devuelta en la venta ----------


def test_ca_m4_15_la_venta_informa_las_unidades_ya_devueltas_de_cada_articulo(
    api, admin, vendedor, venta_a
):
    camisetas, jean = (a["id"] for a in venta_a["articulos"])
    assert [a["cantidad_devuelta"] for a in venta_a["articulos"]] == [0, 0]
    ventas_ruta = f"/api/ventas/{venta_a['id']}"
    assert [
        a["cantidad_devuelta"] for a in api.get(ventas_ruta, headers=admin).json()["articulos"]
    ] == [
        0,
        0,
    ]

    devolver(api, admin, venta_a["id"], [linea(camisetas)])

    for cabecera in (admin, vendedor):
        articulos = api.get(ventas_ruta, headers=cabecera).json()["articulos"]
        assert [(a["id"], a["cantidad_devuelta"]) for a in articulos] == [(camisetas, 1), (jean, 0)]

    devolver(api, admin, venta_a["id"], [linea(camisetas), linea(jean)])
    articulos = api.get(ventas_ruta, headers=admin).json()["articulos"]
    assert [a["cantidad_devuelta"] for a in articulos] == [2, 1]


def test_la_cantidad_devuelta_es_de_cada_venta_y_no_se_mezcla(api, admin, tienda):
    una = vender(api, admin, [art(1, 2)]).json()
    otra = vender(api, admin, [art(1, 2)]).json()

    devolver(api, admin, una["id"], [linea(una["articulos"][0]["id"], 2)])

    def devuelta(venta):
        respuesta = api.get(f"/api/ventas/{venta['id']}", headers=admin)
        return respuesta.json()["articulos"][0]["cantidad_devuelta"]

    assert (devuelta(una), devuelta(otra)) == (2, 0)


def test_calcular_una_venta_no_tiene_devoluciones(api, admin, tienda):
    respuesta = api.post("/api/ventas/calcular", json={"articulos": [art(1, 2)]}, headers=admin)

    assert respuesta.json()["articulos"][0]["cantidad_devuelta"] == 0


@pytest.fixture
def ocho_variantes(crear_producto, crear_variante):
    producto = crear_producto()
    for n in range(8):
        crear_variante(producto["id"], sku=f"M-{n}", talla=str(n), stock_inicial=5)


def test_detallar_una_venta_con_devoluciones_no_hace_una_consulta_por_articulo(
    api, admin, motor, ocho_variantes
):
    uno = vender(api, admin, [art(1)]).json()
    ocho = vender(api, admin, [art(n) for n in range(1, 9)]).json()
    devolver(api, admin, uno["id"], [linea(uno["articulos"][0]["id"])])
    devolver(api, admin, ocho["id"], [linea(a["id"]) for a in ocho["articulos"]])

    consultas_uno = contar_selects(
        motor, lambda: api.get(f"/api/ventas/{uno['id']}", headers=admin)
    )
    consultas_ocho = contar_selects(
        motor, lambda: api.get(f"/api/ventas/{ocho['id']}", headers=admin)
    )

    ultima = api.get(f"/api/ventas/{ocho['id']}", headers=admin).json()["articulos"][7]
    assert ultima["cantidad_devuelta"] == 1
    assert consultas_uno == consultas_ocho


def test_listar_y_detallar_devoluciones_no_hace_una_consulta_por_fila_ni_por_articulo(
    api, admin, motor, ocho_variantes
):
    uno = vender(api, admin, [art(1)]).json()
    ocho = vender(api, admin, [art(n) for n in range(1, 9)]).json()
    d_uno = devolver(api, admin, uno["id"], [linea(uno["articulos"][0]["id"])]).json()
    d_ocho = devolver(api, admin, ocho["id"], [linea(a["id"]) for a in ocho["articulos"]]).json()

    detalle_uno = contar_selects(motor, lambda: api.get(f"{RUTA}/{d_uno['id']}", headers=admin))
    detalle_ocho = contar_selects(motor, lambda: api.get(f"{RUTA}/{d_ocho['id']}", headers=admin))
    una = contar_selects(motor, lambda: api.get(f"{RUTA}?tamano=1", headers=admin))
    todas = contar_selects(motor, lambda: api.get(RUTA, headers=admin))

    assert detalle_uno == detalle_ocho
    assert una == todas


def test_registrar_una_devolucion_no_hace_una_consulta_por_articulo(
    api, admin, motor, ocho_variantes
):
    uno = vender(api, admin, [art(1)]).json()
    ocho = vender(api, admin, [art(n) for n in range(1, 9)]).json()

    consultas_uno = contar_selects(
        motor, lambda: devolver(api, admin, uno["id"], [linea(uno["articulos"][0]["id"])])
    )
    consultas_ocho = contar_selects(
        motor, lambda: devolver(api, admin, ocho["id"], [linea(a["id"]) for a in ocho["articulos"]])
    )

    assert consultas_uno == consultas_ocho


# ---------- Todo o nada ----------


def test_un_fallo_despues_de_aplicar_los_movimientos_deshace_todo(
    api, admin, motor, venta_a, monkeypatch
):
    """Se rompe a propósito el final de la devolución: la transacción entera debe deshacerse."""
    antes = estado(motor)
    real = inventario.aplicar_movimientos

    def aplicar_y_fallar(*argumentos, **claves):
        real(*argumentos, **claves)  # ya hay devolución, detalle, movimientos y stock nuevo
        raise RuntimeError("falla al final")

    monkeypatch.setattr(inventario, "aplicar_movimientos", aplicar_y_fallar)

    respuesta = devolver(api, admin, venta_a["id"], [linea(1), linea(2)])

    assert (respuesta.status_code, codigo(respuesta)) == (500, "ERROR_INTERNO")
    assert estado(motor) == antes
    monkeypatch.undo()
    assert devolver(api, admin, venta_a["id"], [linea(1), linea(2)]).status_code == 201


def test_un_fallo_al_confirmar_deshace_todo(api, admin, motor, venta_a, monkeypatch):
    antes = estado(motor)

    def commit_que_falla(self):
        raise RuntimeError("falla el commit")

    monkeypatch.setattr(Session, "commit", commit_que_falla)
    respuesta = devolver(api, admin, venta_a["id"], [linea(1), linea(2)])
    monkeypatch.undo()

    assert respuesta.status_code == 500
    assert estado(motor) == antes
    assert devolver(api, admin, venta_a["id"], [linea(1), linea(2)]).status_code == 201


def test_un_fallo_despues_de_bloquear_y_antes_de_guardar_no_deja_nada(
    api, admin, motor, venta_a, monkeypatch
):
    antes = estado(motor)

    def calculo_roto(*argumentos, **claves):
        raise RuntimeError("falla el cálculo")

    monkeypatch.setattr(devoluciones, "calcular_reembolso", calculo_roto)
    respuesta = devolver(api, admin, venta_a["id"], [linea(1)])
    monkeypatch.undo()

    assert respuesta.status_code == 500
    assert estado(motor) == antes
    assert devolver(api, admin, venta_a["id"], [linea(1)]).status_code == 201  # sin bloqueos


def test_un_error_esperado_despues_de_guardar_deshace_la_devolucion(
    api, admin, motor, venta_a, monkeypatch
):
    antes = estado(motor)
    real = inventario.aplicar_movimientos

    def aplicar_y_rechazar(*argumentos, **claves):
        real(*argumentos, **claves)
        raise ErrorApi(422, "VALIDACION_FALLIDA", "simulado")

    monkeypatch.setattr(inventario, "aplicar_movimientos", aplicar_y_rechazar)
    respuesta = devolver(api, admin, venta_a["id"], [linea(1), linea(2)])
    monkeypatch.undo()

    assert respuesta.status_code == 422
    assert estado(motor) == antes


def test_el_servicio_deshace_aunque_quien_lo_llama_siga_usando_la_sesion(
    motor, venta_a, monkeypatch
):
    antes = estado(motor)
    real = inventario.aplicar_movimientos

    def aplicar_y_fallar(*argumentos, **claves):
        real(*argumentos, **claves)
        raise ErrorApi(409, "STOCK_INSUFICIENTE", "simulado")

    monkeypatch.setattr(inventario, "aplicar_movimientos", aplicar_y_fallar)
    datos = DevolucionCrear.model_validate(cuerpo(venta_a["id"], [linea(1), linea(2)]))

    with Session(motor, expire_on_commit=False) as sesion:
        usuario = sesion.get(Usuario, 1)
        with pytest.raises(ErrorApi):
            devoluciones.registrar_devolucion(sesion, usuario, datos)
        sesion.commit()  # aunque quien llama confirme después, no debe quedar nada

    assert estado(motor) == antes


def test_un_stock_que_pasaria_el_maximo_da_422_y_no_guarda_nada(api, admin, motor, venta_a):
    with motor.begin() as conexion:
        conexion.execute(text(f"UPDATE variantes SET stock = {ID_MAXIMO} WHERE id = 1"))
    antes = estado(motor)

    respuesta = devolver(api, admin, venta_a["id"], [linea(1)])

    assert (respuesta.status_code, codigo(respuesta)) == (422, "VALIDACION_FALLIDA")
    assert estado(motor) == antes


# ---------- Concurrencia (RN-15, RN-22) ----------


def devolver_en_sesion(motor, id_usuario, venta_id, articulos):
    datos = DevolucionCrear.model_validate(cuerpo(venta_id, articulos))
    with Session(motor, expire_on_commit=False) as sesion:
        return devoluciones.registrar_devolucion(sesion, sesion.get(Usuario, id_usuario), datos)


@pytest.fixture
def lento(monkeypatch):
    """Alarga la transacción de cada devolución: si no bloquearan la venta, dos devoluciones
    leerían lo mismo ("ya devuelto") y pasarían juntas."""
    real = inventario.aplicar_movimientos

    def aplicar_despacio(*argumentos, **claves):
        time.sleep(0.3)
        return real(*argumentos, **claves)

    monkeypatch.setattr(inventario, "aplicar_movimientos", aplicar_despacio)


def test_dos_devoluciones_simultaneas_de_toda_la_linea_una_gana_y_la_otra_da_409(
    motor, venta_a, lento
):
    camisetas = venta_a["articulos"][0]["id"]

    def devolver_todo():
        devolver_en_sesion(motor, 1, venta_a["id"], [linea(camisetas, 2)])

    resultados = competir([devolver_todo, devolver_todo])

    assert sorted(resultados) == ["DEVOLUCION_EXCEDE_VENDIDO", "ok"], resultados
    assert stocks(motor)[1] == 5  # 3 + 2, una sola vez
    assert (contar(motor, "devoluciones"), contar(motor, "detalle_devolucion")) == (1, 1)
    verificar_stock_igual_a_movimientos(motor)


def test_dos_devoluciones_simultaneas_que_juntas_exceden_dejan_pasar_solo_una(
    motor, venta_a, lento
):
    camisetas = venta_a["articulos"][0]["id"]

    resultados = competir(
        [
            lambda: devolver_en_sesion(motor, 1, venta_a["id"], [linea(camisetas, 2)]),
            lambda: devolver_en_sesion(motor, 1, venta_a["id"], [linea(camisetas, 2)]),
            lambda: devolver_en_sesion(motor, 1, venta_a["id"], [linea(camisetas, 1)]),
        ]
    )

    with motor.connect() as conexion:
        devuelto = conexion.scalar(text("SELECT sum(cantidad) FROM detalle_devolucion"))
    assert devuelto <= 2
    assert resultados.count("ok") >= 1
    assert all(r in ("ok", "DEVOLUCION_EXCEDE_VENDIDO") for r in resultados), resultados
    verificar_stock_igual_a_movimientos(motor)


def test_muchas_devoluciones_a_la_vez_devuelven_exactamente_lo_vendido(
    api, admin, motor, tienda, lento
):
    venta = vender(api, admin, [art(1, 5)]).json()
    detalle = venta["articulos"][0]["id"]

    resultados = competir([lambda: devolver_en_sesion(motor, 1, venta["id"], [linea(detalle)])] * 8)

    assert sorted(resultados) == ["DEVOLUCION_EXCEDE_VENDIDO"] * 3 + ["ok"] * 5
    assert stocks(motor)[1] == 5  # lo que había antes de vender
    with motor.connect() as conexion:
        filas = conexion.execute(text("SELECT monto_base, monto_itbms FROM devoluciones")).all()
    assert sum(f[0] for f in filas) == D(venta["base_imponible"])
    assert sum(f[1] for f in filas) == D(venta["itbms"])
    verificar_stock_igual_a_movimientos(motor)


def test_devoluciones_simultaneas_de_lineas_distintas_suman_exactamente_el_total(
    api, admin, motor, crear_producto, crear_variante, lento
):
    """El ITBMS se acumula sobre la venta entera: dos devoluciones de líneas distintas también
    deben turnarse, o las dos restarían del mismo ITBMS ya reembolsado."""
    producto = crear_producto("Barato", costo="0.00", venta="0.05")
    for n in range(6):
        crear_variante(producto["id"], sku=f"B-{n}", talla=f"t{n}", stock_inicial=9)
    venta = vender(api, admin, [art(v, 3) for v in range(1, 7)]).json()
    trabajos = [
        (lambda i=a["id"]: devolver_en_sesion(motor, 1, venta["id"], [linea(i, 1)]))
        for a in venta["articulos"]
        for _ in range(3)
    ]

    resultados = competir(trabajos)

    assert resultados == ["ok"] * 18, resultados
    with motor.connect() as conexion:
        base, itbms, reembolso = conexion.execute(
            text("SELECT sum(monto_base), sum(monto_itbms), sum(monto_reembolso) FROM devoluciones")
        ).one()
    assert (base, itbms, reembolso) == (
        D(venta["base_imponible"]),
        D(venta["itbms"]),
        D(venta["total"]),
    )


def test_una_devolucion_y_una_venta_de_la_misma_variante_a_la_vez_dejan_el_stock_coherente(
    api, admin, motor, tienda
):
    venta = vender(api, admin, [art(1, 2)]).json()
    detalle = venta["articulos"][0]["id"]

    for _ in range(10):
        resultados = competir(
            [
                lambda: devolver_en_sesion(motor, 1, venta["id"], [linea(detalle)]),
                lambda: vender_en_sesion(motor, 1, [art(1)]),
            ]
        )
        assert set(resultados) <= {"ok", "DEVOLUCION_EXCEDE_VENDIDO", "STOCK_INSUFICIENTE"}
        verificar_stock_igual_a_movimientos(motor)
        assert min(stocks(motor).values()) >= 0


def test_devoluciones_de_dos_ventas_distintas_con_variantes_en_orden_opuesto_no_se_bloquean(
    api, admin, motor, tienda, lento
):
    una = vender(api, admin, [art(1, 1), art(2, 1)]).json()
    otra = vender(api, admin, [art(2, 1), art(1, 1)]).json()

    resultados = competir(
        [
            lambda: devolver_en_sesion(
                motor, 1, una["id"], [linea(a["id"]) for a in una["articulos"]]
            ),
            lambda: devolver_en_sesion(
                motor, 1, otra["id"], [linea(a["id"]) for a in reversed(otra["articulos"])]
            ),
        ]
    )

    assert resultados == ["ok", "ok"], resultados
    verificar_stock_igual_a_movimientos(motor)


def test_la_devolucion_espera_el_bloqueo_de_la_venta(api, admin, motor, venta_a):
    """Mientras otra transacción tiene bloqueada la venta, la devolución espera su turno."""
    resultado = []

    def devolver_ahora():
        resultado.append(devolver(api, admin, venta_a["id"], [linea(1)]).status_code)

    with motor.connect() as conexion, conexion.begin():
        conexion.execute(
            text("SELECT id FROM ventas WHERE id = :id FOR NO KEY UPDATE"), {"id": venta_a["id"]}
        )
        hilo = threading.Thread(target=devolver_ahora)
        hilo.start()
        hilo.join(timeout=1.0)
        assert hilo.is_alive(), "la devolución no esperó el bloqueo de la venta"
        assert resultado == []
    hilo.join(timeout=10)

    assert resultado == [201]


# ---------- La base (RN-15, RN-20) ----------


@pytest.fixture
def con_devolucion(motor, venta_a):
    """Venta 1 (líneas 1 y 2, ejemplo A) con la devolución 1 de 1 camiseta (18.00 + 1.26)."""
    with motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO devoluciones (venta_id, usuario_id, motivo, monto_base, monto_itbms,"
                " monto_reembolso) VALUES (1, 1, 'Talla', 18, 1.26, 19.26)"
            )
        )
        conexion.execute(
            text(
                "INSERT INTO detalle_devolucion (devolucion_id, detalle_venta_id, cantidad,"
                " monto_base) VALUES (1, 1, 1, 18)"
            )
        )
    return motor


def insertar(tabla, base, valores):
    columnas = {**base, **valores}
    return (
        f"INSERT INTO {tabla} ({', '.join(columnas)}) "
        f"VALUES ({', '.join(str(v) for v in columnas.values())})"
    )


def devolucion_sql(**valores):
    base = {
        "venta_id": 1,
        "usuario_id": 1,
        "motivo": "'Talla'",
        "monto_base": 18,
        "monto_itbms": 1.26,
        "monto_reembolso": 19.26,
    }
    return insertar("devoluciones", base, valores)


def detalle_sql(**valores):
    base = {"devolucion_id": 1, "detalle_venta_id": 2, "cantidad": 1, "monto_base": 45.5}
    return insertar("detalle_devolucion", base, valores)


def movimiento_sql(**valores):
    base = {
        "variante_id": 1,
        "usuario_id": 1,
        "tipo": "'devolucion'",
        "cantidad": 1,
        "stock_resultante": 4,
        "motivo": "'Devolución'",
        "devolucion_id": 1,
    }
    columnas = {k: v for k, v in {**base, **valores}.items() if v is not None}
    return (
        f"INSERT INTO movimientos_inventario ({', '.join(columnas)}) "
        f"VALUES ({', '.join(str(v) for v in columnas.values())})"
    )


@pytest.mark.parametrize(
    ("sql", "restriccion"),
    [
        (devolucion_sql(motivo="''"), "ck_devoluciones_motivo_no_vacio"),
        (devolucion_sql(motivo="E' \\t\\n '"), "ck_devoluciones_motivo_no_vacio"),
        (
            devolucion_sql(monto_base=-1, monto_reembolso=0.26),
            "ck_devoluciones_monto_base_no_negativo",
        ),
        (
            devolucion_sql(monto_itbms=-1, monto_reembolso=17),
            "ck_devoluciones_monto_itbms_no_negativo",
        ),
        (devolucion_sql(monto_reembolso=19), "ck_devoluciones_reembolso_exacto"),
        (devolucion_sql(venta_id=999), "fk_devoluciones_venta_id_ventas"),
        (devolucion_sql(usuario_id=999), "fk_devoluciones_usuario_id_usuarios"),
        (detalle_sql(cantidad=0), "ck_detalle_devolucion_cantidad_positiva"),
        (detalle_sql(cantidad=-1), "ck_detalle_devolucion_cantidad_positiva"),
        (detalle_sql(monto_base=-1), "ck_detalle_devolucion_monto_base_no_negativo"),
        (detalle_sql(detalle_venta_id=1), "uq_detalle_devolucion_devolucion_id"),  # ya está
        (detalle_sql(detalle_venta_id=999), "fk_detalle_devolucion_detalle_venta_id_detalle_venta"),
        (detalle_sql(devolucion_id=999), "fk_detalle_devolucion_devolucion_id_devoluciones"),
        # RN-20: `devolucion` con una devolución que no existe, sin origen o con otro origen.
        (
            movimiento_sql(devolucion_id=999),
            "fk_movimientos_inventario_devolucion_id_devoluciones",
        ),
        (movimiento_sql(devolucion_id=None), "ck_movimientos_inventario_origen_segun_tipo"),
        (movimiento_sql(venta_id=1), "ck_movimientos_inventario_origen_segun_tipo"),
        (
            movimiento_sql(tipo="'venta'", cantidad=-1, stock_resultante=2),
            "ck_movimientos_inventario_origen_segun_tipo",
        ),
        # RESTRICT: nada con historial se borra.
        ("DELETE FROM ventas WHERE id = 1", None),  # tiene detalle y devoluciones
        (
            "DELETE FROM detalle_venta WHERE id = 1",
            "fk_detalle_devolucion_detalle_venta_id_detalle_venta",
        ),
        (
            "DELETE FROM devoluciones WHERE id = 1",
            "fk_detalle_devolucion_devolucion_id_devoluciones",
        ),
        ("DELETE FROM usuarios WHERE id = 1", None),
    ],
)
def test_la_base_rechaza_lo_que_las_reglas_prohiben(con_devolucion, sql, restriccion):
    with pytest.raises((IntegrityError, DataError)) as error, con_devolucion.begin() as conexion:
        conexion.execute(text(sql))
    if restriccion:
        assert error.value.orig.diag.constraint_name == restriccion


def test_la_base_no_deja_borrar_una_venta_con_devoluciones(con_devolucion):
    with con_devolucion.begin() as conexion:
        conexion.execute(text("DELETE FROM detalle_devolucion"))
        conexion.execute(text("DELETE FROM detalle_venta"))
        conexion.execute(text("DELETE FROM movimientos_inventario"))  # los de la venta

    with pytest.raises(IntegrityError) as error, con_devolucion.begin() as conexion:
        conexion.execute(text("DELETE FROM ventas WHERE id = 1"))

    assert error.value.orig.diag.constraint_name == "fk_devoluciones_venta_id_ventas"


def test_la_base_no_deja_borrar_una_devolucion_que_origino_movimientos(api, admin, motor, venta_a):
    devolver(api, admin, venta_a["id"], [linea(1)])
    with motor.begin() as conexion:
        conexion.execute(text("DELETE FROM detalle_devolucion"))

    with pytest.raises(IntegrityError) as error, motor.begin() as conexion:
        conexion.execute(text("DELETE FROM devoluciones WHERE id = 1"))

    assert error.value.orig.diag.constraint_name == (
        "fk_movimientos_inventario_devolucion_id_devoluciones"
    )


def test_la_base_acepta_un_movimiento_de_devolucion_con_devolucion_real(con_devolucion):
    with con_devolucion.begin() as conexion:
        conexion.execute(text(movimiento_sql()))


def test_la_base_acepta_una_devolucion_de_monto_cero(con_devolucion):
    """Una línea de centavos puede reembolsar 0.00 en una devolución parcial."""
    with con_devolucion.begin() as conexion:
        conexion.execute(text(devolucion_sql(monto_base=0, monto_itbms=0, monto_reembolso=0)))


def test_la_base_guarda_la_fecha_de_la_devolucion_por_defecto(con_devolucion):
    with con_devolucion.connect() as conexion:
        assert conexion.scalar(text("SELECT fecha FROM devoluciones")) is not None
