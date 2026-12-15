"""Reportes (issue #10): CA-M7-06 a CA-M7-10, límites de día de Panamá, validación, permisos,
consultas y una comparación con un cálculo independiente en Python sobre datos al azar.

Los datos salen de la API (ventas, devoluciones, productos). Solo las fechas se corrigen con SQL
(la API usa la hora actual) y el volumen de CA-M7-10 se inserta con SQL por velocidad.
"""

import random
import threading
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from datetime import time as hora
from decimal import Decimal

import pytest
from sqlalchemy import event, text

from app.services import reportes
from tests.test_devoluciones import devolver, linea
from tests.test_ventas import art, camisetas_10, vender

RUTA = "/api/reportes"
D = Decimal
PANAMA = timezone(timedelta(hours=-5))
CERO = "0.00"


def codigo(respuesta):
    return respuesta.json()["error"]["codigo"]


def campos(respuesta):
    return [problema["campo"] for problema in respuesta.json()["error"]["detalle"]]


def pedir(api, cabecera, reporte, **parametros):
    return api.get(f"{RUTA}/{reporte}", params=parametros, headers=cabecera)


def ok(api, cabecera, reporte, **parametros):
    respuesta = pedir(api, cabecera, reporte, **parametros)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def fechar_venta(motor, venta_id, fecha):
    with motor.begin() as conexion:
        conexion.execute(
            text("UPDATE ventas SET fecha = :f WHERE id = :id"), {"f": fecha, "id": venta_id}
        )


def fechar_devolucion(motor, devolucion_id, fecha):
    with motor.begin() as conexion:
        conexion.execute(
            text("UPDATE devoluciones SET fecha = :f WHERE id = :id"),
            {"f": fecha, "id": devolucion_id},
        )


# ---------- CA-M7-06: ventas por día, con el ejemplo de api.md ----------


@pytest.fixture
def ejemplo(api, admin, motor, tienda, crear_promocion):
    """Ejemplo A de RN-12 (total 87.21) el 14/12 y devolución de 1 camiseta (19.26) el 15/12."""
    camisetas_10(crear_promocion, tienda)
    venta = vender(api, admin, [art(1, 2), art(2, 1)]).json()
    assert venta["total"] == "87.21"
    devolucion = devolver(api, admin, venta["id"], [linea(venta["articulos"][0]["id"])]).json()
    assert devolucion["monto_reembolso"] == "19.26"
    fechar_venta(motor, venta["id"], "2026-12-14 10:00:00-05")
    fechar_devolucion(motor, devolucion["id"], "2026-12-15 09:00:00-05")
    return venta


def test_ca_m7_06_los_totales_restan_las_devoluciones_como_en_api_md(api, admin, ejemplo):
    cuerpo = ok(api, admin, "ventas-por-dia", desde="2026-12-14", hasta="2026-12-15")

    assert cuerpo == {
        "desde": "2026-12-14",
        "hasta": "2026-12-15",
        "dias": [
            {
                "fecha": "2026-12-14",
                "num_ventas": 1,
                "ventas_total": "87.21",
                "devoluciones_total": "0.00",
                "neto": "87.21",
            },
            {
                "fecha": "2026-12-15",
                "num_ventas": 0,
                "ventas_total": "0.00",
                "devoluciones_total": "19.26",
                "neto": "-19.26",
            },
        ],
        "totales": {
            "num_ventas": 1,
            "ventas_total": "87.21",
            "devoluciones_total": "19.26",
            "neto": "67.95",
        },
    }


def test_los_dias_sin_movimiento_salen_en_cero_y_el_rango_es_inclusivo(api, admin, ejemplo):
    cuerpo = ok(api, admin, "ventas-por-dia", desde="2026-12-12", hasta="2026-12-17")

    assert [d["fecha"] for d in cuerpo["dias"]] == [f"2026-12-{n}" for n in range(12, 18)]
    vacios = [d for d in cuerpo["dias"] if d["fecha"] not in ("2026-12-14", "2026-12-15")]
    assert len(vacios) == 4
    for dia in vacios:
        assert dia == {
            "fecha": dia["fecha"],
            "num_ventas": 0,
            "ventas_total": CERO,
            "devoluciones_total": CERO,
            "neto": CERO,
        }
    assert cuerpo["totales"]["neto"] == "67.95"


def test_un_solo_dia_y_un_rango_sin_datos(api, admin, ejemplo):
    uno = ok(api, admin, "ventas-por-dia", desde="2026-12-14", hasta="2026-12-14")
    assert [d["fecha"] for d in uno["dias"]] == ["2026-12-14"]
    assert uno["totales"]["ventas_total"] == "87.21"

    vacio = ok(api, admin, "ventas-por-dia", desde="2025-01-01", hasta="2025-01-03")
    assert len(vacio["dias"]) == 3
    assert vacio["totales"] == {
        "num_ventas": 0,
        "ventas_total": CERO,
        "devoluciones_total": CERO,
        "neto": CERO,
    }


def test_sin_ninguna_venta_el_reporte_responde_en_ceros(api, admin, motor):
    cuerpo = ok(api, admin, "ventas-por-dia", desde="2026-12-14", hasta="2026-12-14")
    assert cuerpo["totales"]["neto"] == CERO


def test_una_devolucion_se_atribuye_a_su_dia_aunque_la_venta_sea_de_antes_del_periodo(
    api, admin, motor, ejemplo
):
    # El período solo incluye el día de la devolución: la venta queda fuera.
    cuerpo = ok(api, admin, "ventas-por-dia", desde="2026-12-15", hasta="2026-12-16")

    assert cuerpo["totales"] == {
        "num_ventas": 0,
        "ventas_total": CERO,
        "devoluciones_total": "19.26",
        "neto": "-19.26",
    }


# ---------- Límites de día de Panamá (UTC-5) ----------


@pytest.fixture
def limites(api, admin, motor, tienda):
    """Cuatro ventas de 1 camiseta (21.40) en los bordes de los días de Panamá y tres
    devoluciones en otros bordes. Hora de Panamá entre paréntesis.

    Ventas: 1 = 13/12 23:59:59 (04:59:59Z del 14), 2 = 14/12 00:00:00 (05:00:00Z),
    3 = 14/12 23:59:59.999999 (04:59:59.999999Z del 15), 4 = 15/12 00:00:00 (05:00:00Z).
    Devoluciones: de la venta 1 el 14/12 00:00; de la 2 el 14/12 23:59:59.999999; de la 3 el
    15/12 00:00."""
    for _ in range(4):
        assert vender(api, admin, [art(1)]).status_code == 201
    ventas = [
        "2026-12-14 04:59:59+00",
        "2026-12-14 05:00:00+00",
        "2026-12-15 04:59:59.999999+00",
        "2026-12-15 05:00:00+00",
    ]
    for n, fecha in enumerate(ventas, start=1):
        fechar_venta(motor, n, fecha)
    devoluciones = {
        1: "2026-12-14 05:00:00+00",
        2: "2026-12-15 04:59:59.999999+00",
        3: "2026-12-15 05:00:00+00",
    }
    for venta, fecha in devoluciones.items():  # la línea de la venta n tiene id n
        respuesta = devolver(api, admin, venta, [linea(venta)])
        assert respuesta.status_code == 201, respuesta.text
        fechar_devolucion(motor, respuesta.json()["id"], fecha)


def test_los_limites_de_las_23_59_y_las_00_00_de_panama_caen_en_el_dia_correcto(
    api, admin, limites
):
    cuerpo = ok(api, admin, "ventas-por-dia", desde="2026-12-13", hasta="2026-12-15")

    assert [
        (d["fecha"], d["num_ventas"], d["ventas_total"], d["devoluciones_total"], d["neto"])
        for d in cuerpo["dias"]
    ] == [
        ("2026-12-13", 1, "21.40", "0.00", "21.40"),
        ("2026-12-14", 2, "42.80", "42.80", "0.00"),
        ("2026-12-15", 1, "21.40", "21.40", "0.00"),
    ]
    assert cuerpo["totales"]["num_ventas"] == 4
    assert cuerpo["totales"]["neto"] == "21.40"


@pytest.mark.parametrize(
    ("dia", "ventas", "devoluciones"),
    [
        ("2026-12-12", "0.00", "0.00"),
        ("2026-12-13", "21.40", "0.00"),
        ("2026-12-14", "42.80", "42.80"),
        ("2026-12-15", "21.40", "21.40"),
        ("2026-12-16", "0.00", "0.00"),
    ],
)
def test_un_solo_dia_incluye_ambos_extremos_y_nada_mas(
    api, admin, limites, dia, ventas, devoluciones
):
    totales = ok(api, admin, "ventas-por-dia", desde=dia, hasta=dia)["totales"]
    assert (totales["ventas_total"], totales["devoluciones_total"]) == (ventas, devoluciones)


def test_mas_vendidos_respeta_los_mismos_limites_de_dia(api, admin, limites):
    # Camisetas: el 13 se vende 1; el 14 se venden 2 y se devuelven 2; el 15 se vende y devuelve 1.
    dia_13 = ok(api, admin, "mas-vendidos", desde="2026-12-13", hasta="2026-12-13")
    assert dia_13["items"] == [{"clave": "Camiseta", "producto_id": 1, "unidades": 1}]
    dia_14 = ok(api, admin, "mas-vendidos", desde="2026-12-14", hasta="2026-12-14")
    assert dia_14["items"] == []  # 2 vendidas - 2 devueltas = 0: no es "más vendido"
    dia_15 = ok(api, admin, "mas-vendidos", desde="2026-12-15", hasta="2026-12-15")
    assert dia_15["items"] == []
    todo = ok(api, admin, "mas-vendidos", desde="2026-12-13", hasta="2026-12-15")
    assert todo["items"] == [{"clave": "Camiseta", "producto_id": 1, "unidades": 1}]


# ---------- Validación ----------


@pytest.mark.parametrize("reporte", ["ventas-por-dia", "mas-vendidos", "ganancia"])
def test_desde_y_hasta_son_obligatorios_y_deben_ser_fechas(api, admin, reporte):
    assert campos(pedir(api, admin, reporte)) == ["desde", "hasta"]
    assert campos(pedir(api, admin, reporte, desde="2026-12-01")) == ["hasta"]
    assert campos(pedir(api, admin, reporte, hasta="2026-12-01")) == ["desde"]
    for malo in ("ayer", "2026-13-01", "2026-02-30", "", "2026-12-01T10:30:00"):
        respuesta = pedir(api, admin, reporte, desde=malo, hasta="2026-12-31")
        assert respuesta.status_code == 422, malo
        assert campos(respuesta) == ["desde"]
        assert codigo(respuesta) == "VALIDACION_FALLIDA"


@pytest.mark.parametrize("reporte", ["ventas-por-dia", "mas-vendidos", "ganancia"])
def test_desde_posterior_a_hasta_da_422_en_hasta(api, admin, reporte):
    respuesta = pedir(api, admin, reporte, desde="2026-12-15", hasta="2026-12-14")

    assert respuesta.status_code == 422
    assert campos(respuesta) == ["hasta"]


def test_ventas_por_dia_acepta_366_dias_y_rechaza_367(api, admin):
    uno = ok(api, admin, "ventas-por-dia", desde="2026-01-01", hasta="2027-01-01")
    assert len(uno["dias"]) == 366

    respuesta = pedir(api, admin, "ventas-por-dia", desde="2026-01-01", hasta="2027-01-02")
    assert respuesta.status_code == 422
    assert campos(respuesta) == ["hasta"]


def test_fechas_extremas(api, admin):
    assert ok(api, admin, "mas-vendidos", desde="0001-01-01", hasta="9999-12-31")["items"] == []
    primero = ok(api, admin, "ventas-por-dia", desde="0001-01-01", hasta="0001-01-03")
    assert [d["fecha"] for d in primero["dias"]] == ["0001-01-01", "0001-01-02", "0001-01-03"]
    ultimo = ok(api, admin, "ventas-por-dia", desde="9999-12-30", hasta="9999-12-31")
    assert [d["fecha"] for d in ultimo["dias"]] == ["9999-12-30", "9999-12-31"]
    demasiado = pedir(api, admin, "ventas-por-dia", desde="0001-01-01", hasta="9999-12-31")
    assert demasiado.status_code == 422


@pytest.mark.parametrize("reporte", ["mas-vendidos", "ganancia"])
@pytest.mark.parametrize("limite", ["0", "-1", "101", "x", "1.5", ""])
def test_limite_fuera_de_rango_da_422(api, admin, reporte, limite):
    respuesta = pedir(api, admin, reporte, desde="2026-12-01", hasta="2026-12-31", limite=limite)
    assert respuesta.status_code == 422
    assert campos(respuesta) == ["limite"]


@pytest.mark.parametrize("agrupar", ["color", "Producto", "", "talla,producto"])
def test_agrupar_por_solo_acepta_producto_o_talla(api, admin, agrupar):
    respuesta = pedir(
        api, admin, "mas-vendidos", desde="2026-12-01", hasta="2026-12-31", agrupar_por=agrupar
    )
    assert respuesta.status_code == 422
    assert campos(respuesta) == ["agrupar_por"]


@pytest.mark.parametrize("categoria_id", ["0", "-3", "x", "2147483648"])
def test_categoria_id_invalido_da_422(api, admin, categoria_id):
    respuesta = pedir(
        api,
        admin,
        "mas-vendidos",
        desde="2026-12-01",
        hasta="2026-12-31",
        categoria_id=categoria_id,
    )
    assert respuesta.status_code == 422
    assert campos(respuesta) == ["categoria_id"]


def test_una_categoria_que_no_existe_da_404(api, admin, tienda):
    respuesta = pedir(
        api, admin, "mas-vendidos", desde="2026-12-01", hasta="2026-12-31", categoria_id=99
    )

    assert respuesta.status_code == 404
    assert codigo(respuesta) == "NO_ENCONTRADO"
    assert respuesta.json()["error"]["detalle"] == {"recurso": "categoria", "id": 99}


def test_el_limite_por_defecto_y_el_maximo_valen_10_y_100():
    assert (reportes.LIMITE_DEFECTO, reportes.LIMITE_MAXIMO) == (10, 100)


# ---------- Permisos (CA-M7-07) ----------

RUTAS = [
    ("ventas-por-dia", {"desde": "2026-12-01", "hasta": "2026-12-31"}),
    ("mas-vendidos", {"desde": "2026-12-01", "hasta": "2026-12-31"}),
    ("ganancia", {"desde": "2026-12-01", "hasta": "2026-12-31"}),
    ("valor-inventario", {}),
]


@pytest.mark.parametrize(("reporte", "parametros"), RUTAS)
def test_ca_m7_07_el_vendedor_recibe_403(api, vendedor, reporte, parametros):
    respuesta = pedir(api, vendedor, reporte, **parametros)

    assert respuesta.status_code == 403
    assert codigo(respuesta) == "PERMISO_DENEGADO"


@pytest.mark.parametrize(("reporte", "parametros"), RUTAS)
def test_sin_sesion_recibe_401(api, reporte, parametros):
    respuesta = api.get(f"{RUTA}/{reporte}", params=parametros)

    assert respuesta.status_code == 401
    assert codigo(respuesta) == "NO_AUTENTICADO"


@pytest.mark.parametrize(("reporte", "parametros"), RUTAS)
def test_el_rol_se_revisa_antes_que_los_parametros(api, vendedor, reporte, parametros):
    assert pedir(api, vendedor, reporte).status_code == 403
    assert pedir(api, vendedor, reporte, desde="x", hasta="y", limite="0").status_code == 403


@pytest.mark.parametrize(("reporte", "parametros"), RUTAS)
def test_los_reportes_solo_aceptan_get(api, admin, reporte, parametros):
    for metodo in ("post", "put", "patch", "delete"):
        respuesta = getattr(api, metodo)(f"{RUTA}/{reporte}", headers=admin)
        assert respuesta.status_code == 405


# ---------- CA-M7-08: más vendidos ----------


@pytest.fixture
def jeans(api, admin, motor, crear_producto, crear_variante, crear_categoria):
    """Jeans (categoría 1): Jean slim con tallas 32 y 30. Camisetas (categoría 2): Camiseta M.

    Ventas del 14/12: talla 32 x5, talla 30 x3, camiseta x4. Una devolución del 14/12 de 1 jean 32.
    Neto: 32 = 4, 30 = 3, M = 4."""
    jeans = crear_categoria("Jeans")
    camisetas = crear_categoria("Camisetas")
    jean = crear_producto("Jean slim", categoria_id=jeans["id"])
    camiseta = crear_producto("Camiseta", categoria_id=camisetas["id"], costo="9.00", venta="20.00")
    crear_variante(jean["id"], sku="J-32", talla="32", color="negro", stock_inicial=50)
    crear_variante(jean["id"], sku="J-30", talla="30", color="negro", stock_inicial=50)
    crear_variante(camiseta["id"], sku="C-M", talla="M", color="azul", stock_inicial=50)
    venta = vender(api, admin, [art(1, 5), art(2, 3), art(3, 4)]).json()
    fechar_venta(motor, venta["id"], "2026-12-14 10:00:00-05")
    devolucion = devolver(api, admin, venta["id"], [linea(venta["articulos"][0]["id"])]).json()
    fechar_devolucion(motor, devolucion["id"], "2026-12-14 15:00:00-05")
    return {"jeans": jeans, "camisetas": camisetas}


def test_ca_m7_08_tallas_de_jeans_con_unidades_netas_de_mayor_a_menor(api, admin, jeans):
    cuerpo = ok(
        api,
        admin,
        "mas-vendidos",
        desde="2026-12-01",
        hasta="2026-12-31",
        agrupar_por="talla",
        categoria_id=jeans["jeans"]["id"],
    )

    assert cuerpo == {
        "agrupar_por": "talla",
        "desde": "2026-12-01",
        "hasta": "2026-12-31",
        "categoria": {"id": jeans["jeans"]["id"], "nombre": "Jeans"},
        "items": [{"clave": "32", "unidades": 4}, {"clave": "30", "unidades": 3}],
    }


def test_sin_categoria_entran_todas_y_el_empate_se_ordena_por_la_clave(api, admin, jeans):
    cuerpo = ok(
        api, admin, "mas-vendidos", desde="2026-12-01", hasta="2026-12-31", agrupar_por="talla"
    )

    assert cuerpo["categoria"] is None
    # 32 y M empatan en 4: orden alfabético byte a byte ("3" va antes que "M").
    assert [(i["clave"], i["unidades"]) for i in cuerpo["items"]] == [
        ("32", 4),
        ("M", 4),
        ("30", 3),
    ]


def test_por_producto_lleva_producto_id_y_filtra_por_categoria(api, admin, jeans):
    todos = ok(api, admin, "mas-vendidos", desde="2026-12-01", hasta="2026-12-31")
    assert todos["agrupar_por"] == "producto"
    assert todos["items"] == [
        {"clave": "Jean slim", "producto_id": 1, "unidades": 7},
        {"clave": "Camiseta", "producto_id": 2, "unidades": 4},
    ]
    solo = ok(
        api,
        admin,
        "mas-vendidos",
        desde="2026-12-01",
        hasta="2026-12-31",
        categoria_id=jeans["camisetas"]["id"],
    )
    assert solo["items"] == [{"clave": "Camiseta", "producto_id": 2, "unidades": 4}]
    assert solo["categoria"] == {"id": jeans["camisetas"]["id"], "nombre": "Camisetas"}


def test_una_categoria_sin_ventas_da_lista_vacia(api, admin, jeans, crear_categoria):
    vacia = crear_categoria("Zapatos")

    cuerpo = ok(
        api, admin, "mas-vendidos", desde="2026-12-01", hasta="2026-12-31", categoria_id=vacia["id"]
    )

    assert cuerpo["items"] == []
    assert cuerpo["categoria"]["nombre"] == "Zapatos"


def test_dos_productos_con_el_mismo_nombre_son_dos_filas(
    api, admin, motor, crear_producto, crear_variante
):
    uno = crear_producto("Polo")
    otro = crear_producto("Polo")
    crear_variante(uno["id"], sku="P-1", talla="S", stock_inicial=10)
    crear_variante(otro["id"], sku="P-2", talla="S", stock_inicial=10)
    venta = vender(api, admin, [art(1, 2), art(2, 3)]).json()
    fechar_venta(motor, venta["id"], "2026-12-14 10:00:00-05")

    cuerpo = ok(api, admin, "mas-vendidos", desde="2026-12-14", hasta="2026-12-14")

    assert cuerpo["items"] == [
        {"clave": "Polo", "producto_id": otro["id"], "unidades": 3},
        {"clave": "Polo", "producto_id": uno["id"], "unidades": 2},
    ]


def test_el_empate_por_producto_se_ordena_por_id_ascendente(
    api, admin, motor, crear_producto, crear_variante
):
    for n in range(3):
        producto = crear_producto(f"Zeta {3 - n}")  # los nombres van al revés que los ids
        crear_variante(producto["id"], sku=f"E-{n}", talla="S", stock_inicial=10)
    venta = vender(api, admin, [art(3), art(1), art(2)]).json()
    fechar_venta(motor, venta["id"], "2026-12-14 10:00:00-05")

    cuerpo = ok(api, admin, "mas-vendidos", desde="2026-12-14", hasta="2026-12-14")

    assert [i["producto_id"] for i in cuerpo["items"]] == [1, 2, 3]


def test_la_talla_no_distingue_mayusculas_entre_productos(
    api, admin, motor, crear_producto, crear_variante
):
    uno = crear_producto("Polo")
    otro = crear_producto("Short")
    crear_variante(uno["id"], sku="A-1", talla="M", stock_inicial=10)
    crear_variante(otro["id"], sku="A-2", talla="m", stock_inicial=10)
    venta = vender(api, admin, [art(1, 2), art(2, 3)]).json()
    fechar_venta(motor, venta["id"], "2026-12-14 10:00:00-05")

    cuerpo = ok(
        api, admin, "mas-vendidos", desde="2026-12-14", hasta="2026-12-14", agrupar_por="talla"
    )

    assert cuerpo["items"] == [{"clave": "M", "unidades": 5}]  # "M" va antes que "m" (bytes)


def test_unidades_netas_cero_o_negativas_no_aparecen(api, admin, motor, tienda):
    # Venta del 10/12 (2 camisetas y 1 jean), todo devuelto el 14/12.
    venta = vender(api, admin, [art(1, 2), art(2, 1)]).json()
    fechar_venta(motor, venta["id"], "2026-12-10 10:00:00-05")
    lineas = [linea(a["id"], a["cantidad"]) for a in venta["articulos"]]
    devolucion = devolver(api, admin, venta["id"], lineas).json()
    fechar_devolucion(motor, devolucion["id"], "2026-12-14 10:00:00-05")

    # Período de la devolución sola: neto negativo. Período de todo: neto 0.
    assert ok(api, admin, "mas-vendidos", desde="2026-12-14", hasta="2026-12-14")["items"] == []
    assert ok(api, admin, "mas-vendidos", desde="2026-12-01", hasta="2026-12-31")["items"] == []
    solo_venta = ok(api, admin, "mas-vendidos", desde="2026-12-10", hasta="2026-12-13")
    assert [i["unidades"] for i in solo_venta["items"]] == [2, 1]


def test_una_devolucion_del_periodo_resta_aunque_la_venta_sea_anterior(api, admin, motor, tienda):
    antes = vender(api, admin, [art(1, 3)]).json()
    fechar_venta(motor, antes["id"], "2026-11-20 10:00:00-05")
    despues = vender(api, admin, [art(1, 1)]).json()
    fechar_venta(motor, despues["id"], "2026-12-14 10:00:00-05")
    devolucion = devolver(api, admin, antes["id"], [linea(antes["articulos"][0]["id"], 2)]).json()
    fechar_devolucion(motor, devolucion["id"], "2026-12-14 12:00:00-05")

    cuerpo = ok(api, admin, "mas-vendidos", desde="2026-12-01", hasta="2026-12-31")

    assert cuerpo["items"] == []  # 1 vendida - 2 devueltas = -1
    noviembre = ok(api, admin, "mas-vendidos", desde="2026-11-01", hasta="2026-11-30")
    assert noviembre["items"][0]["unidades"] == 3


def test_el_limite_recorta_la_lista_y_el_defecto_es_10(
    api, admin, motor, crear_producto, crear_variante
):
    for n in range(12):
        producto = crear_producto(f"Producto {n:02d}")
        crear_variante(producto["id"], sku=f"L-{n:02d}", talla="S", stock_inicial=100)
    # El producto n vende n + 1 unidades.
    venta = vender(api, admin, [art(n + 1, n + 1) for n in range(12)]).json()
    fechar_venta(motor, venta["id"], "2026-12-14 10:00:00-05")

    por_defecto = ok(api, admin, "mas-vendidos", desde="2026-12-14", hasta="2026-12-14")
    assert [i["unidades"] for i in por_defecto["items"]] == [12, 11, 10, 9, 8, 7, 6, 5, 4, 3]

    dos = ok(api, admin, "mas-vendidos", desde="2026-12-14", hasta="2026-12-14", limite=2)
    assert [i["unidades"] for i in dos["items"]] == [12, 11]
    todos = ok(api, admin, "mas-vendidos", desde="2026-12-14", hasta="2026-12-14", limite=100)
    assert len(todos["items"]) == 12


# ---------- Ganancia (issue #39) ----------

SIN_GANANCIA = {
    "unidades": 0,
    "ingresos": CERO,
    "costo": CERO,
    "ganancia": CERO,
}


def producto_de(cuerpo, producto_id):
    return next(p for p in cuerpo["productos"] if p["producto_id"] == producto_id)


def test_ganancia_resta_el_costo_congelado_y_las_devoluciones_como_en_api_md(api, admin, ejemplo):
    # Venta del 14/12: 2 camisetas con 10 % (neto 36.00, costo 18.00) y 1 jean (45.50, costo 22.00).
    # Devolución del 15/12 de 1 camiseta: base 18.00, costo congelado 9.00.
    cuerpo = ok(api, admin, "ganancia", desde="2026-12-14", hasta="2026-12-15")

    assert cuerpo == {
        "desde": "2026-12-14",
        "hasta": "2026-12-15",
        "totales": {"ingresos": "63.50", "costo": "31.00", "ganancia": "32.50"},
        "productos": [
            {
                "producto_id": 2,
                "producto": "Jean slim",
                "unidades": 1,
                "ingresos": "45.50",
                "costo": "22.00",
                "ganancia": "23.50",
            },
            {
                "producto_id": 1,
                "producto": "Camiseta",
                "unidades": 1,
                "ingresos": "18.00",
                "costo": "9.00",
                "ganancia": "9.00",
            },
        ],
    }


def test_ganancia_no_cambia_al_cambiar_el_precio_de_costo_del_producto(api, admin, ejemplo):
    antes = ok(api, admin, "ganancia", desde="2026-12-14", hasta="2026-12-15")

    cambio = api.patch(
        "/api/productos/1", json={"precio_costo": "15.00", "precio_venta": "30.00"}, headers=admin
    )
    assert cambio.status_code == 200, cambio.text
    cambio = api.patch("/api/productos/2", json={"precio_costo": "1.00"}, headers=admin)
    assert cambio.status_code == 200, cambio.text

    assert ok(api, admin, "ganancia", desde="2026-12-14", hasta="2026-12-15") == antes


def test_ganancia_descuenta_la_promocion_pero_no_el_itbms(api, admin, ejemplo):
    # La camiseta se vende a 20.00 y el 10 % la deja en 18.00 por unidad: sin ITBMS.
    cuerpo = ok(api, admin, "ganancia", desde="2026-12-14", hasta="2026-12-14")

    camiseta = producto_de(cuerpo, 1)
    assert camiseta["ingresos"] == "36.00"
    assert camiseta["costo"] == "18.00"
    assert camiseta["ganancia"] == "18.00"
    assert cuerpo["totales"] == {"ingresos": "81.50", "costo": "40.00", "ganancia": "41.50"}


def test_ganancia_una_devolucion_en_otro_periodo_da_cifras_negativas(api, admin, ejemplo):
    # El período solo tiene la devolución del 15/12: la venta queda fuera.
    cuerpo = ok(api, admin, "ganancia", desde="2026-12-15", hasta="2026-12-16")

    assert cuerpo["productos"] == [
        {
            "producto_id": 1,
            "producto": "Camiseta",
            "unidades": -1,
            "ingresos": "-18.00",
            "costo": "-9.00",
            "ganancia": "-9.00",
        }
    ]
    assert cuerpo["totales"] == {"ingresos": "-18.00", "costo": "-9.00", "ganancia": "-9.00"}


def test_ganancia_una_devolucion_parcial_solo_resta_lo_devuelto(api, admin, motor, tienda):
    venta = vender(api, admin, [art(1, 4)]).json()  # 4 camisetas a 20.00, costo 9.00
    devolucion = devolver(api, admin, venta["id"], [linea(venta["articulos"][0]["id"], 1)]).json()
    fechar_venta(motor, venta["id"], "2026-12-14 10:00:00-05")
    fechar_devolucion(motor, devolucion["id"], "2026-12-14 12:00:00-05")

    cuerpo = ok(api, admin, "ganancia", desde="2026-12-14", hasta="2026-12-14")

    assert cuerpo["productos"] == [
        {
            "producto_id": 1,
            "producto": "Camiseta",
            "unidades": 3,
            "ingresos": "60.00",
            "costo": "27.00",
            "ganancia": "33.00",
        }
    ]
    assert cuerpo["totales"] == {"ingresos": "60.00", "costo": "27.00", "ganancia": "33.00"}


def test_ganancia_suma_una_sola_vez_dos_variantes_del_mismo_producto(
    api, admin, tienda, crear_variante
):
    otra = crear_variante(1, sku="CAM-XL", talla="XL", stock_inicial=10)["id"]
    venta = vender(api, admin, [art(1, 2), art(otra, 3)]).json()  # 5 a 20.00, costo 9.00
    for articulo in venta["articulos"]:  # dos devoluciones: una unidad de cada talla
        assert devolver(api, admin, venta["id"], [linea(articulo["id"], 1)]).status_code == 201

    cuerpo = ok(api, admin, "ganancia", desde="2020-01-01", hasta="2099-12-31")

    esperado = {"ingresos": "60.00", "costo": "27.00", "ganancia": "33.00"}  # 3 unidades netas
    assert cuerpo["totales"] == esperado
    assert cuerpo["productos"] == [
        {"producto_id": 1, "producto": "Camiseta", "unidades": 3, **esperado}
    ]


def test_ganancia_incluye_productos_con_ganancia_cero(api, admin, tienda, crear_promocion):
    # Una promoción del 100 % se limita al piso de costo (RN-19): ingresos = costo, ganancia 0.
    camisetas_10(crear_promocion, tienda, pct="100.00")
    assert vender(api, admin, [art(1)]).status_code == 201
    assert vender(api, admin, [art(2)]).status_code == 201

    cuerpo = ok(api, admin, "ganancia", desde="2020-01-01", hasta="2099-12-31")

    assert [(p["producto_id"], p["ganancia"]) for p in cuerpo["productos"]] == [
        (2, "23.50"),
        (1, "0.00"),
    ]
    assert producto_de(cuerpo, 1)["ingresos"] == "9.00"


def test_ganancia_un_empate_se_ordena_por_producto_id(
    api, admin, tienda, crear_producto, crear_variante
):
    # "Abrigo" (id 3) se ordena antes que "Camiseta" (id 1) por nombre, pero no por id.
    abrigo = crear_producto("Abrigo", costo="9.00", venta="20.00")
    crear_variante(abrigo["id"], sku="ABR-M", talla="M", color="gris", stock_inicial=5)
    assert vender(api, admin, [art(3), art(1)]).status_code == 201

    cuerpo = ok(api, admin, "ganancia", desde="2020-01-01", hasta="2099-12-31")

    assert [(p["producto_id"], p["ganancia"]) for p in cuerpo["productos"]] == [
        (1, "11.00"),
        (3, "11.00"),
    ]


def test_ganancia_los_totales_son_de_todos_los_productos_no_solo_de_los_mostrados(
    api, admin, ejemplo
):
    uno = ok(api, admin, "ganancia", desde="2026-12-14", hasta="2026-12-15", limite=1)

    assert [p["producto_id"] for p in uno["productos"]] == [2]  # solo el de más ganancia
    assert uno["totales"] == {"ingresos": "63.50", "costo": "31.00", "ganancia": "32.50"}


def test_ganancia_sin_movimiento_responde_en_ceros(api, admin, motor):
    cuerpo = ok(api, admin, "ganancia", desde="2026-12-14", hasta="2026-12-14")

    assert cuerpo == {
        "desde": "2026-12-14",
        "hasta": "2026-12-14",
        "totales": {"ingresos": CERO, "costo": CERO, "ganancia": CERO},
        "productos": [],
    }


def test_ganancia_acepta_cualquier_rango_porque_no_hay_una_fila_por_dia(api, admin):
    cuerpo = ok(api, admin, "ganancia", desde="0001-01-01", hasta="9999-12-31")

    assert cuerpo["productos"] == []
    assert cuerpo["totales"]["ganancia"] == CERO


@pytest.mark.parametrize(
    ("dia", "unidades", "ingresos", "costo", "ganancia"),
    [
        ("2026-12-12", 0, "0.00", "0.00", "0.00"),
        ("2026-12-13", 1, "20.00", "9.00", "11.00"),
        ("2026-12-14", 0, "0.00", "0.00", "0.00"),  # 2 vendidas y 2 devueltas
        ("2026-12-15", 0, "0.00", "0.00", "0.00"),  # 1 vendida y 1 devuelta
        ("2026-12-16", 0, "0.00", "0.00", "0.00"),
    ],
)
def test_ganancia_respeta_los_limites_del_dia_de_panama(
    api, admin, limites, dia, unidades, ingresos, costo, ganancia
):
    cuerpo = ok(api, admin, "ganancia", desde=dia, hasta=dia)

    assert cuerpo["totales"] == {"ingresos": ingresos, "costo": costo, "ganancia": ganancia}
    esperado = (
        [{"producto_id": 1, "producto": "Camiseta", **SIN_GANANCIA, "unidades": unidades}]
        if dia in ("2026-12-14", "2026-12-15", "2026-12-13")
        else []
    )
    if dia == "2026-12-13":
        esperado[0].update(ingresos=ingresos, costo=costo, ganancia=ganancia)
    assert cuerpo["productos"] == esperado


def test_ganancia_lee_la_base_en_una_sola_sentencia(api, admin, motor, ejemplo):
    sola = sentencias(
        motor, lambda: pedir(api, admin, "ganancia", desde="2026-12-14", hasta="2026-12-15")
    )

    assert len(sola) == 2  # la otra consulta es la del usuario
    assert "detalle_venta" in sola[1] and "detalle_devolucion" in sola[1]
    assert "precio_costo" not in sola[1]  # nunca el costo actual del catálogo


# ---------- CA-M7-09: valor del inventario ----------


def test_ca_m7_09_valor_a_costo_y_a_precio_de_venta(api, admin, tienda):
    # Camiseta: stock 5, costo 9.00, venta 20.00. Jean: stock 3, costo 22.00, venta 45.50.
    cuerpo = ok(api, admin, "valor-inventario")

    assert cuerpo == {
        "valor_costo": "111.00",  # 5 x 9 + 3 x 22
        "valor_venta": "236.50",  # 5 x 20 + 3 x 45.50
        "unidades": 8,
        "variantes": 2,
    }


def test_el_valor_cuenta_todas_las_variantes_activas_o_no_y_las_de_stock_cero(
    api, admin, tienda, crear_producto, crear_variante
):
    inactivo = crear_producto("Viejo", costo="10.00", venta="15.00")
    crear_variante(inactivo["id"], sku="V-1", talla="S", stock_inicial=4)
    crear_variante(inactivo["id"], sku="V-2", talla="M", stock_inicial=0)
    desactivar = api.patch(
        f"/api/productos/{inactivo['id']}", json={"activo": False}, headers=admin
    )
    assert desactivar.status_code == 200

    cuerpo = ok(api, admin, "valor-inventario")

    assert cuerpo == {
        "valor_costo": "151.00",  # 111.00 + 4 x 10
        "valor_venta": "296.50",  # 236.50 + 4 x 15
        "unidades": 12,
        "variantes": 4,
    }


def test_el_valor_usa_el_stock_actual_despues_de_vender_y_devolver(api, admin, tienda):
    venta = vender(api, admin, [art(1, 2), art(2, 1)]).json()
    assert ok(api, admin, "valor-inventario")["unidades"] == 5
    devolver(api, admin, venta["id"], [linea(venta["articulos"][1]["id"])])

    cuerpo = ok(api, admin, "valor-inventario")

    # Stock: camiseta 3 y jean 3 -> costo 3 x 9 + 3 x 22 = 93, venta 3 x 20 + 3 x 45.50 = 196.50
    assert (cuerpo["unidades"], cuerpo["valor_costo"], cuerpo["valor_venta"]) == (
        6,
        "93.00",
        "196.50",
    )


def test_sin_variantes_el_valor_es_cero(api, admin, motor):
    assert ok(api, admin, "valor-inventario") == {
        "valor_costo": "0.00",
        "valor_venta": "0.00",
        "unidades": 0,
        "variantes": 0,
    }


def test_el_valor_no_se_desborda_con_stock_y_precios_enormes(
    api, admin, motor, crear_producto, crear_variante
):
    producto = crear_producto("Caro", costo="9999999999.99", venta="9999999999.99")
    crear_variante(producto["id"], sku="C-1", talla="S", stock_inicial=2_000_000_000)

    cuerpo = ok(api, admin, "valor-inventario")

    esperado = D("9999999999.99") * 2_000_000_000
    assert cuerpo["valor_costo"] == f"{esperado:.2f}"
    assert cuerpo["valor_venta"] == f"{esperado:.2f}"


# ---------- Consultas: una por reporte, sin importar el tamaño ----------


def sentencias(motor, accion):
    registradas = []

    def registrar(conexion, cursor, sentencia, *resto):
        if threading.current_thread().name.startswith("alertas-n8n"):
            return  # el hilo del webhook (RN-23) corre aparte de la solicitud: no cuenta
        registradas.append(sentencia)

    event.listen(motor, "before_cursor_execute", registrar)
    try:
        accion()
    finally:
        event.remove(motor, "before_cursor_execute", registrar)
    return [s for s in registradas if s.lstrip().upper().startswith("SELECT")]


def test_cada_reporte_lee_la_base_en_una_sola_sentencia(api, admin, motor, ejemplo):
    # Una sola sentencia = una sola vista consistente. La otra consulta es la del usuario.
    por_dia = sentencias(
        motor, lambda: pedir(api, admin, "ventas-por-dia", desde="2026-12-14", hasta="2026-12-15")
    )
    mas = sentencias(
        motor, lambda: pedir(api, admin, "mas-vendidos", desde="2026-12-14", hasta="2026-12-15")
    )
    valor = sentencias(motor, lambda: pedir(api, admin, "valor-inventario"))

    assert len(por_dia) == len(mas) == len(valor) == 2
    assert "ventas" in por_dia[1] and "devoluciones" in por_dia[1]
    assert "detalle_venta" in mas[1] and "detalle_devolucion" in mas[1]
    assert "variantes" in valor[1]


def test_el_numero_de_consultas_no_crece_con_los_datos_ni_con_los_dias(api, admin, motor, tienda):
    def consultas():
        peticiones = [
            ("ventas-por-dia", {"desde": "2026-12-14", "hasta": "2026-12-16"}),
            ("ventas-por-dia", {"desde": "2026-01-01", "hasta": "2026-12-31"}),
            (
                "mas-vendidos",
                {
                    "desde": "2026-12-01",
                    "hasta": "2026-12-31",
                    "agrupar_por": "talla",
                    "categoria_id": 1,
                },
            ),
            ("mas-vendidos", {"desde": "2026-12-01", "hasta": "2026-12-31"}),
            ("valor-inventario", {}),
        ]
        return tuple(
            len(sentencias(motor, lambda r=reporte, p=parametros: pedir(api, admin, r, **p)))
            for reporte, parametros in peticiones
        )

    pocas = consultas()
    for _ in range(3):  # el jean de la tienda de ejemplo tiene stock 3
        venta = vender(api, admin, [art(1), art(2)])
        assert venta.status_code == 201
        devolver(api, admin, venta.json()["id"], [linea(venta.json()["articulos"][0]["id"])])
    muchas = consultas()

    assert pocas == muchas == (2, 2, 3, 2, 2)  # con categoría hay una consulta más: la categoría


# ---------- Comparación con un cálculo independiente en Python ----------

TALLAS = ["S", "M", "m", "L", "30", "32"]


def momento_al_azar(azar: random.Random, dia: date) -> datetime:
    """Hora de Panamá al azar; con más frecuencia los bordes 00:00:00 y 23:59:59.999999."""
    borde = azar.choice([None, None, hora.min, hora.max])
    if borde is not None:
        return datetime.combine(dia, borde, tzinfo=PANAMA)
    return datetime.combine(dia, hora.min, tzinfo=PANAMA) + timedelta(seconds=azar.randrange(86400))


@pytest.mark.parametrize("semilla", [1, 2, 3])
def test_los_tres_reportes_coinciden_con_un_calculo_independiente(
    api, admin, motor, crear_categoria, crear_producto, crear_variante, semilla
):
    azar = random.Random(semilla)
    categorias = [crear_categoria(nombre)["id"] for nombre in ("Jeans", "Camisetas", "Abrigos")]
    nombres = ["Jean", "Polo", "Abrigo"]  # se repiten a propósito: se agrupa por id, no por nombre
    inicial = 1000
    variantes = {}  # id -> {producto_id, nombre, categoria_id, talla, costo, venta}
    for n in range(7):
        costo = D(azar.randrange(500, 3000)) / 100
        precio = costo + D(azar.randrange(0, 2000)) / 100
        categoria_id = azar.choice(categorias)
        producto = crear_producto(
            azar.choice(nombres),
            categoria_id=categoria_id,
            costo=f"{costo:.2f}",
            venta=f"{precio:.2f}",
        )
        for color, talla in enumerate(azar.sample(TALLAS, azar.randint(1, 3))):
            variante = crear_variante(
                producto["id"],
                sku=f"V{n}-{color}",
                talla=talla,
                color=f"c{color}",
                stock_inicial=inicial,
            )
            variantes[variante["id"]] = {
                "producto_id": producto["id"],
                "nombre": producto["nombre"],
                "categoria_id": categoria_id,
                "talla": talla,
                "costo": costo,
                "venta": precio,
            }

    inicio = date(2026, 12, 1)
    ventas = []  # el oráculo: fecha, total y líneas (variante, cantidad, id de la línea)
    for _ in range(30):
        elegidas = azar.sample(sorted(variantes), azar.randint(1, 3))
        respuesta = vender(api, admin, [art(v, azar.randint(1, 5)) for v in elegidas])
        assert respuesta.status_code == 201, respuesta.text
        cuerpo = respuesta.json()
        fecha = momento_al_azar(azar, inicio + timedelta(days=azar.randrange(10)))
        fechar_venta(motor, cuerpo["id"], fecha)
        ventas.append(
            {
                "id": cuerpo["id"],
                "fecha": fecha,
                "total": D(cuerpo["total"]),
                "lineas": [(a["variante_id"], a["cantidad"], a["id"]) for a in cuerpo["articulos"]],
            }
        )

    devoluciones = []  # fecha, reembolso y líneas (variante, cantidad)
    for venta in azar.sample(ventas, 12):
        elegidas = azar.sample(venta["lineas"], azar.randint(1, len(venta["lineas"])))
        pedidas = [(v, azar.randint(1, c), d) for v, c, d in elegidas]
        respuesta = devolver(api, admin, venta["id"], [linea(d, c) for _, c, d in pedidas])
        assert respuesta.status_code == 201, respuesta.text
        cuerpo = respuesta.json()
        fecha = momento_al_azar(azar, venta["fecha"].date() + timedelta(days=azar.randrange(6)))
        fechar_devolucion(motor, cuerpo["id"], fecha)
        devoluciones.append(
            {
                "fecha": fecha,
                "reembolso": D(cuerpo["monto_reembolso"]),
                "lineas": [(v, c) for v, c, _ in pedidas],
            }
        )

    # --- Ventas por día ---
    desde, hasta = date(2026, 11, 29), date(2026, 12, 18)
    cuerpo = ok(api, admin, "ventas-por-dia", desde=desde.isoformat(), hasta=hasta.isoformat())
    esperado = []
    dia = desde
    while dia <= hasta:
        del_dia = [v for v in ventas if v["fecha"].date() == dia]
        devueltas = [d for d in devoluciones if d["fecha"].date() == dia]
        vendido = sum((v["total"] for v in del_dia), D(0))
        devuelto = sum((d["reembolso"] for d in devueltas), D(0))
        esperado.append(
            {
                "fecha": dia.isoformat(),
                "num_ventas": len(del_dia),
                "ventas_total": f"{vendido:.2f}",
                "devoluciones_total": f"{devuelto:.2f}",
                "neto": f"{vendido - devuelto:.2f}",
            }
        )
        dia += timedelta(days=1)
    assert cuerpo["dias"] == esperado
    total_vendido = sum(v["total"] for v in ventas)
    total_devuelto = sum(d["reembolso"] for d in devoluciones)
    assert cuerpo["totales"] == {
        "num_ventas": len(ventas),
        "ventas_total": f"{total_vendido:.2f}",
        "devoluciones_total": f"{total_devuelto:.2f}",
        "neto": f"{total_vendido - total_devuelto:.2f}",
    }

    # --- Más vendidos: varios períodos, por producto y por talla, con y sin categoría ---
    for _ in range(12):
        d1 = inicio + timedelta(days=azar.randrange(-1, 14))
        d2 = d1 + timedelta(days=azar.randrange(0, 8))
        categoria_id = azar.choice([None, *categorias])
        for agrupar in ("producto", "talla"):
            netas = defaultdict(int)
            tallas_vistas = defaultdict(set)

            def sumar(
                variante_id,
                unidades,
                agrupar=agrupar,
                categoria_id=categoria_id,
                netas=netas,
                tallas_vistas=tallas_vistas,
            ):
                datos = variantes[variante_id]
                if categoria_id is not None and datos["categoria_id"] != categoria_id:
                    return
                if agrupar == "producto":
                    netas[datos["producto_id"]] += unidades
                else:
                    netas[datos["talla"].lower()] += unidades
                    tallas_vistas[datos["talla"].lower()].add(datos["talla"])

            for v in ventas:
                if d1 <= v["fecha"].date() <= d2:
                    for variante_id, cantidad, _ in v["lineas"]:
                        sumar(variante_id, cantidad)
            for dev in devoluciones:
                if d1 <= dev["fecha"].date() <= d2:
                    for variante_id, cantidad in dev["lineas"]:
                        sumar(variante_id, -cantidad)

            if agrupar == "producto":
                items = []
                for menos, producto_id in sorted((-u, k) for k, u in netas.items() if u > 0):
                    nombre = next(
                        d["nombre"] for d in variantes.values() if d["producto_id"] == producto_id
                    )
                    items.append({"clave": nombre, "producto_id": producto_id, "unidades": -menos})
            else:
                ordenado = sorted((-u, min(tallas_vistas[k])) for k, u in netas.items() if u > 0)
                items = [{"clave": clave, "unidades": -menos} for menos, clave in ordenado]

            limite = azar.choice([1, 3, 10, 100])
            parametros = {
                "desde": d1.isoformat(),
                "hasta": d2.isoformat(),
                "agrupar_por": agrupar,
                "limite": limite,
            }
            if categoria_id is not None:
                parametros["categoria_id"] = categoria_id
            respuesta = ok(api, admin, "mas-vendidos", **parametros)
            assert respuesta["items"] == items[:limite], (agrupar, d1, d2, categoria_id, limite)

    # --- Valor del inventario: stock inicial, menos lo vendido, más lo devuelto ---
    stock = dict.fromkeys(variantes, inicial)
    for v in ventas:
        for variante_id, cantidad, _ in v["lineas"]:
            stock[variante_id] -= cantidad
    for dev in devoluciones:
        for variante_id, cantidad in dev["lineas"]:
            stock[variante_id] += cantidad
    valor_costo = sum(stock[i] * variantes[i]["costo"] for i in variantes)
    valor_venta = sum(stock[i] * variantes[i]["venta"] for i in variantes)
    assert ok(api, admin, "valor-inventario") == {
        "valor_costo": f"{valor_costo:.2f}",
        "valor_venta": f"{valor_venta:.2f}",
        "unidades": sum(stock.values()),
        "variantes": len(variantes),
    }


# ---------- CA-M7-10: volumen y tiempo ----------

VENTAS = 10_000
DEVUELTAS = VENTAS // 10


@pytest.fixture
def volumen(api, admin, motor, tienda):
    """10 000 ventas de 2026 (una al día, en ciclos de 365 días) con 2 líneas cada una
    (1 camiseta de 20.00 y 1 jean de 45.50) y la décima parte con la camiseta devuelta.

    Cada venta: subtotal 65.50, ITBMS 4.59, total 70.09. Cada devolución: 20.00 + 1.40 = 21.40.
    Se inserta con SQL porque son decenas de miles de filas; los CHECK de la base siguen vigentes.
    """
    with motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO ventas (usuario_id, fecha, subtotal, descuento_total,"
                " base_imponible, itbms_pct, itbms, total) "
                "SELECT 1, timestamptz '2026-01-01 12:00:00-05'"
                " + ((n - 1) % 365) * interval '1 day',"
                " 65.50, 0, 65.50, 7, 4.59, 70.09 FROM generate_series(1, :n) AS n"
            ),
            {"n": VENTAS},
        )
        for variante, precio, costo in ((1, "20.00", "9.00"), (2, "45.50", "22.00")):
            conexion.execute(
                text(
                    "INSERT INTO detalle_venta (venta_id, variante_id, cantidad, precio_unitario,"
                    " costo_unitario, importe_bruto, importe_neto) "
                    f"SELECT id, {variante}, 1, {precio}, {costo}, {precio}, {precio} FROM ventas"
                )
            )
        conexion.execute(
            text(
                "INSERT INTO devoluciones (venta_id, usuario_id, fecha, motivo, monto_base,"
                " monto_itbms, monto_reembolso) "
                "SELECT id, 1, fecha + interval '1 hour', 'Talla', 20.00, 1.40, 21.40 "
                "FROM ventas WHERE id % 10 = 0"
            )
        )
        conexion.execute(
            text(
                "INSERT INTO detalle_devolucion (devolucion_id, detalle_venta_id, cantidad,"
                " monto_base) SELECT d.id, dv.id, 1, 20.00 FROM devoluciones d "
                "JOIN detalle_venta dv ON dv.venta_id = d.venta_id AND dv.variante_id = 1"
            )
        )
    with motor.connect().execution_options(isolation_level="AUTOCOMMIT") as conexion:
        conexion.execute(text("ANALYZE"))


def medir(api, admin, reporte, **parametros):
    inicio = time.perf_counter()
    respuesta = ok(api, admin, reporte, **parametros)
    return respuesta, time.perf_counter() - inicio


def test_ca_m7_10_cada_reporte_responde_en_menos_de_3_segundos_con_volumen(api, admin, volumen):
    anual, t_dias = medir(api, admin, "ventas-por-dia", desde="2026-01-01", hasta="2026-12-31")
    por_producto, t_producto = medir(
        api, admin, "mas-vendidos", desde="2026-01-01", hasta="2026-12-31"
    )
    por_talla, t_talla = medir(
        api,
        admin,
        "mas-vendidos",
        desde="2026-01-01",
        hasta="2026-12-31",
        agrupar_por="talla",
        categoria_id=1,
    )
    valor, t_valor = medir(api, admin, "valor-inventario")

    # Los números son correctos con ese volumen (no solo rápidos).
    assert anual["totales"] == {
        "num_ventas": VENTAS,
        "ventas_total": f"{D('70.09') * VENTAS:.2f}",
        "devoluciones_total": f"{D('21.40') * DEVUELTAS:.2f}",
        "neto": f"{D('70.09') * VENTAS - D('21.40') * DEVUELTAS:.2f}",
    }
    assert len(anual["dias"]) == 365
    assert por_producto["items"] == [
        {"clave": "Jean slim", "producto_id": 2, "unidades": VENTAS},
        {"clave": "Camiseta", "producto_id": 1, "unidades": VENTAS - DEVUELTAS},
    ]
    # La categoría 1 es Camisetas: solo su talla M, sin las unidades devueltas.
    assert por_talla["items"] == [{"clave": "M", "unidades": VENTAS - DEVUELTAS}]
    assert valor["unidades"] == 8
    # Márgenes amplios: en una máquina normal cada uno tarda décimas de segundo.
    for segundos in (t_dias, t_producto, t_talla, t_valor):
        assert segundos < 3, segundos


def test_los_filtros_de_fecha_pueden_usar_los_indices_de_ventas_y_devoluciones(motor, volumen):
    def plan(consulta):
        with motor.connect() as conexion:
            filas = conexion.execute(text(f"EXPLAIN {consulta}")).scalars().all()
        return "\n".join(filas)

    un_dia = "fecha >= '2026-06-01 00:00:00-05' AND fecha < '2026-06-02 00:00:00-05'"
    assert "ix_ventas_fecha" in plan(f"SELECT sum(total) FROM ventas WHERE {un_dia}")
    assert "ix_devoluciones_fecha" in plan(
        f"SELECT sum(monto_reembolso) FROM devoluciones WHERE {un_dia}"
    )
