"""Inventario (issue #5): ajustes, movimientos, stock inicial y el servicio que cambia el stock."""

import threading
from datetime import UTC, datetime

import pytest
from pydantic import TypeAdapter
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errores import ErrorApi
from app.models import Rol, TipoMovimiento, Variante
from app.schemas.comun import ID_MAXIMO, FechaHoraSalida
from app.schemas.inventario import AjusteCrear
from app.services import inventario
from app.services.inventario import Cambio
from tests.conftest import verificar_stock_igual_a_movimientos
from tests.test_catalogo_base import _competir
from tests.test_catalogo_productos import contar_selects

RUTA_AJUSTES = "/api/inventario/ajustes"
RUTA_MOVIMIENTOS = "/api/inventario/movimientos"


def codigo(respuesta):
    return respuesta.json()["error"]["codigo"]


def campos(respuesta):
    """Los `campo` de un 422, en orden."""
    return [problema["campo"] for problema in respuesta.json()["error"]["detalle"]]


@pytest.fixture
def variante(crear_producto, crear_variante):
    """Variante `JEAN-32-NEG` con stock 5."""
    return crear_variante(crear_producto()["id"], stock_inicial=5)


@pytest.fixture
def usuario_id(nuevo_usuario):
    """Id de un administrador para llamar al servicio sin pasar por la API."""
    return nuevo_usuario("servicio@x.com", Rol.ADMINISTRADOR.value, "Servicio").id


@pytest.fixture
def tres_variantes(crear_producto, crear_variante):
    """Tres variantes con stock 5, 5 y 1."""
    producto = crear_producto()
    return [
        crear_variante(producto["id"], sku=f"V-{n}", talla=str(n), stock_inicial=stock)
        for n, stock in [(1, 5), (2, 5), (3, 1)]
    ]


def stock_de(api, admin, variante_id):
    return api.get(f"/api/variantes/{variante_id}", headers=admin).json()["stock"]


def movimientos(api, admin, consulta=""):
    respuesta = api.get(f"{RUTA_MOVIMIENTOS}{consulta}", headers=admin)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def ajustar(api, admin, variante_id, tipo="dano", motivo="Mancha de tinta", **extra):
    cuerpo = {"variante_id": variante_id, "tipo": tipo, "motivo": motivo, **extra}
    return api.post(RUTA_AJUSTES, json=cuerpo, headers=admin)


# ---------- CA-M2-04 (parte de #5): stock inicial ----------


def test_ca_m2_04_stock_inicial_crea_variante_y_movimiento_inventario_inicial(
    api, admin, motor, crear_producto, crear_variante
):
    variante = crear_variante(crear_producto()["id"], stock_inicial=5)

    assert variante["stock"] == 5
    assert stock_de(api, admin, variante["id"]) == 5
    [mov] = movimientos(api, admin)["items"]
    assert (mov["tipo"], mov["cantidad"], mov["stock_resultante"]) == ("inventario_inicial", 5, 5)
    assert mov["motivo"] == "Inventario inicial"
    assert mov["usuario"]["nombre"] == "Admin"
    assert (mov["venta_id"], mov["compra_id"], mov["devolucion_id"]) == (None, None, None)
    verificar_stock_igual_a_movimientos(motor)


def test_sin_stock_inicial_o_con_cero_no_hay_movimiento(api, admin, crear_producto, crear_variante):
    producto = crear_producto()
    sin_enviar = crear_variante(producto["id"], sku="A-1")
    en_cero = crear_variante(producto["id"], sku="A-2", talla="L", stock_inicial=0)

    assert (sin_enviar["stock"], en_cero["stock"]) == (0, 0)
    assert movimientos(api, admin)["total"] == 0


def test_stock_inicial_invalido_da_422_y_no_crea_la_variante(api, admin, crear_producto):
    producto = crear_producto()
    for valor in [-1, 2**31, 5.0, 2.5, "5", True, None]:
        respuesta = api.post(
            f"/api/productos/{producto['id']}/variantes",
            json={"sku": "A-1", "talla": "M", "color": "rojo", "stock_inicial": valor},
            headers=admin,
        )

        assert respuesta.status_code == 422, valor
        assert campos(respuesta) == ["stock_inicial"], valor
    assert api.get("/api/variantes", headers=admin).json()["total"] == 0


def test_stock_inicial_maximo_cabe_y_un_sku_repetido_no_deja_movimiento_huerfano(
    api, admin, motor, crear_producto, crear_variante
):
    producto = crear_producto()
    crear_variante(producto["id"], sku="A-1", stock_inicial=ID_MAXIMO)
    repetida = api.post(
        f"/api/productos/{producto['id']}/variantes",
        json={"sku": "a-1", "talla": "L", "color": "azul", "stock_inicial": 7},
        headers=admin,
    )

    assert codigo(repetida) == "SKU_DUPLICADO"
    assert movimientos(api, admin)["total"] == 1
    verificar_stock_igual_a_movimientos(motor)


def test_si_falla_el_movimiento_inicial_tampoco_queda_la_variante(
    api, admin, motor, crear_producto, monkeypatch
):
    def falla(*args, **kwargs):
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(inventario, "aplicar_movimientos", falla)
    producto = crear_producto()

    respuesta = api.post(
        f"/api/productos/{producto['id']}/variantes",
        json={"sku": "A-1", "talla": "M", "color": "rojo", "stock_inicial": 3},
        headers=admin,
    )

    assert respuesta.status_code == 500
    assert api.get("/api/variantes", headers=admin).json()["total"] == 0


# ---------- Ajustes por la API ----------


def test_ca_m6_01_dano_mayor_al_stock_da_409_y_no_cambia_nada(
    api, admin, motor, crear_producto, crear_variante
):
    variante = crear_variante(crear_producto()["id"], stock_inicial=3)

    respuesta = ajustar(api, admin, variante["id"], cantidad=5)

    assert respuesta.status_code == 409
    assert codigo(respuesta) == "STOCK_INSUFICIENTE"
    assert respuesta.json()["error"]["detalle"] == [
        {"variante_id": variante["id"], "sku": "JEAN-32-NEG", "solicitado": 5, "disponible": 3}
    ]
    assert stock_de(api, admin, variante["id"]) == 3
    assert movimientos(api, admin)["total"] == 1  # solo el inicial
    verificar_stock_igual_a_movimientos(motor)


def test_ca_m6_04_dano_y_luego_extravio_dejan_dos_movimientos_con_usuario_y_motivo(
    api, admin, motor, variante
):
    primero = ajustar(api, admin, variante["id"], "dano", "  Mancha de tinta  ", cantidad=1)
    segundo = ajustar(api, admin, variante["id"], "extravio", "No aparece en bodega", cantidad=1)

    assert primero.status_code == segundo.status_code == 201
    cuerpo = primero.json()
    assert cuerpo["stock"] == 4
    assert cuerpo["movimiento"] == {
        "id": 2,
        "fecha": cuerpo["movimiento"]["fecha"],
        "variante_id": variante["id"],
        "sku": "JEAN-32-NEG",
        "tipo": "ajuste_dano",
        "cantidad": -1,
        "stock_resultante": 4,
        "motivo": "Mancha de tinta",  # sin espacios laterales
        "usuario": {"id": 1, "nombre": "Admin"},
        "venta_id": None,
        "compra_id": None,
        "devolucion_id": None,
    }
    assert segundo.json()["stock"] == 3
    assert stock_de(api, admin, variante["id"]) == 3
    tipos = [(m["tipo"], m["cantidad"], m["motivo"]) for m in movimientos(api, admin)["items"]]
    assert tipos == [
        ("ajuste_extravio", -1, "No aparece en bodega"),
        ("ajuste_dano", -1, "Mancha de tinta"),
        ("inventario_inicial", 5, "Inventario inicial"),
    ]
    verificar_stock_igual_a_movimientos(motor)


def test_ca_m6_05_conteo_registra_la_diferencia_y_sin_diferencia_da_422(
    api, admin, motor, variante
):
    abajo = ajustar(api, admin, variante["id"], "conteo", "Conteo físico", stock_contado=4)
    igual = ajustar(api, admin, variante["id"], "conteo", "Conteo físico", stock_contado=4)

    assert abajo.status_code == 201
    assert abajo.json()["stock"] == 4
    assert (abajo.json()["movimiento"]["tipo"], abajo.json()["movimiento"]["cantidad"]) == (
        "ajuste_conteo",
        -1,
    )
    assert igual.status_code == 422
    assert codigo(igual) == "SIN_DIFERENCIA"
    assert movimientos(api, admin)["total"] == 2  # el inicial y el conteo


def test_conteo_hacia_arriba_y_hasta_cero_o_el_maximo(api, admin, motor, variante):
    for contado, diferencia in [(9, 4), (0, -9), (ID_MAXIMO, ID_MAXIMO)]:
        respuesta = ajustar(api, admin, variante["id"], "conteo", "Conteo", stock_contado=contado)
        assert respuesta.status_code == 201, respuesta.text
        assert respuesta.json()["movimiento"]["cantidad"] == diferencia
        assert respuesta.json()["stock"] == contado
    verificar_stock_igual_a_movimientos(motor)


def test_ajuste_de_un_producto_inactivo_esta_permitido(api, admin, crear_producto, crear_variante):
    producto = crear_producto()
    variante = crear_variante(producto["id"], stock_inicial=2)
    api.patch(f"/api/productos/{producto['id']}", json={"activo": False}, headers=admin)

    assert ajustar(api, admin, variante["id"], cantidad=1).status_code == 201


def test_variante_inexistente_da_404_con_detalle(api, admin):
    respuesta = ajustar(api, admin, 999, cantidad=1)

    assert respuesta.status_code == 404
    assert respuesta.json()["error"]["detalle"] == {"recurso": "variante", "id": 999}


# ---------- Validación del cuerpo del ajuste ----------


CUERPOS_INVALIDOS = [
    # El campo equivocado, los dos o ninguno
    ({"tipo": "dano", "stock_contado": 3}, ["cantidad", "stock_contado"]),
    ({"tipo": "extravio", "stock_contado": 3}, ["cantidad", "stock_contado"]),
    ({"tipo": "conteo", "cantidad": 1}, ["cantidad", "stock_contado"]),
    ({"tipo": "dano", "cantidad": 1, "stock_contado": 3}, ["stock_contado"]),
    ({"tipo": "conteo", "cantidad": 1, "stock_contado": 3}, ["cantidad"]),
    ({"tipo": "dano"}, ["cantidad"]),
    ({"tipo": "conteo"}, ["stock_contado"]),
    ({"tipo": "dano", "cantidad": None}, ["cantidad"]),
    ({"tipo": "conteo", "stock_contado": None}, ["stock_contado"]),
    # Valores fuera de rango o de otro tipo
    ({"tipo": "dano", "cantidad": 0}, ["cantidad"]),
    ({"tipo": "dano", "cantidad": -1}, ["cantidad"]),
    ({"tipo": "dano", "cantidad": 2**31}, ["cantidad"]),
    ({"tipo": "dano", "cantidad": 1.0}, ["cantidad"]),
    ({"tipo": "dano", "cantidad": "1"}, ["cantidad"]),
    ({"tipo": "dano", "cantidad": True}, ["cantidad"]),
    ({"tipo": "conteo", "stock_contado": -1}, ["stock_contado"]),
    ({"tipo": "conteo", "stock_contado": 2**31}, ["stock_contado"]),
    ({"tipo": "conteo", "stock_contado": 4.0}, ["stock_contado"]),
    ({"tipo": "conteo", "stock_contado": 10**30}, ["stock_contado"]),
    # Tipo y campos desconocidos
    ({"tipo": "devolucion", "cantidad": 1}, ["tipo"]),
    ({"tipo": "dano", "cantidad": 1, "stock": 3}, ["stock"]),
    ({"tipo": "dano", "cantidad": 1, "usuario_id": 3}, ["usuario_id"]),
    # Motivo
    ({"tipo": "dano", "cantidad": 1, "motivo": ""}, ["motivo"]),
    ({"tipo": "dano", "cantidad": 1, "motivo": "   "}, ["motivo"]),
    ({"tipo": "dano", "cantidad": 1, "motivo": "\t\n"}, ["motivo"]),
    ({"tipo": "dano", "cantidad": 1, "motivo": "a\x00b"}, ["motivo"]),
    ({"tipo": "dano", "cantidad": 1, "motivo": "x" * 201}, ["motivo"]),
    ({"tipo": "dano", "cantidad": 1, "motivo": None}, ["motivo"]),
    ({"tipo": "dano", "cantidad": 1, "motivo": 5}, ["motivo"]),
    # variante_id
    *[
        ({"tipo": "dano", "cantidad": 1, "variante_id": valor}, ["variante_id"])
        for valor in (0, -1, 2**31, 10**30, 1.0, "1", None, True)
    ],
]


def test_un_cuerpo_invalido_da_422_con_el_campo_correcto_y_no_cambia_nada(
    api, admin, motor, variante
):
    for cuerpo, esperado in CUERPOS_INVALIDOS:
        respuesta = api.post(
            RUTA_AJUSTES, json={"variante_id": 1, "motivo": "Daño", **cuerpo}, headers=admin
        )

        assert respuesta.status_code == 422, cuerpo
        assert campos(respuesta) == esperado, cuerpo
    assert movimientos(api, admin)["total"] == 1  # solo el inicial
    verificar_stock_igual_a_movimientos(motor)


def test_motivo_con_sustituto_suelto_da_422(api, admin, variante):
    cuerpo = b'{"variante_id": 1, "tipo": "dano", "cantidad": 1, "motivo": "a\\ud800b"}'

    respuesta = api.post(
        RUTA_AJUSTES, content=cuerpo, headers={**admin, "Content-Type": "application/json"}
    )

    assert respuesta.status_code == 422
    assert campos(respuesta) == ["motivo"]


def test_motivo_de_200_caracteres_se_acepta(api, admin, variante):
    assert ajustar(api, admin, variante["id"], motivo="x" * 200, cantidad=1).status_code == 201


def test_cuerpo_que_no_es_json_da_422(api, admin):
    respuesta = api.post(RUTA_AJUSTES, content=b"{no es json", headers=admin)

    assert respuesta.status_code == 422


# ---------- Roles y rutas ----------


def test_el_vendedor_recibe_403_en_todo(api, vendedor, variante):
    cuerpo = {"variante_id": variante["id"], "tipo": "dano", "cantidad": 1, "motivo": "x"}

    assert api.post(RUTA_AJUSTES, json=cuerpo, headers=vendedor).status_code == 403
    assert api.get(RUTA_MOVIMIENTOS, headers=vendedor).status_code == 403


def test_sin_token_da_401(api):
    assert api.get(RUTA_MOVIMIENTOS).status_code == 401
    assert api.post(RUTA_AJUSTES, json={}).status_code == 401


def test_ca_m6_07_no_se_puede_editar_ni_borrar_movimientos(api, admin, variante):
    for metodo in ("put", "patch", "delete"):
        respuesta = getattr(api, metodo)(RUTA_MOVIMIENTOS, headers=admin)
        assert respuesta.status_code == 405, metodo
        assert codigo(respuesta) == "METODO_NO_PERMITIDO"
        assert "GET" in respuesta.headers["allow"]

        # Un movimiento concreto no tiene ruta alguna.
        assert getattr(api, metodo)(f"{RUTA_MOVIMIENTOS}/1", headers=admin).status_code == 404
    assert api.get(f"{RUTA_MOVIMIENTOS}/1", headers=admin).status_code == 404


# ---------- Listado de movimientos ----------


@pytest.fixture
def historial(api, admin, motor, nuevo_usuario, cabecera, crear_producto, crear_variante):
    """Movimientos de dos variantes y dos usuarios, con fechas fijas (en UTC)."""
    otro = cabecera(nuevo_usuario("otra@x.com", Rol.ADMINISTRADOR.value, "Otra"))
    producto = crear_producto()
    a = crear_variante(producto["id"], sku="A-1", talla="S", stock_inicial=10)  # id 1
    b = crear_variante(producto["id"], sku="B-1", talla="M", stock_inicial=10)  # id 2
    assert ajustar(api, admin, a["id"], cantidad=1).status_code == 201  # 3
    assert ajustar(api, otro, a["id"], "extravio", cantidad=1).status_code == 201  # 4
    assert ajustar(api, otro, b["id"], "conteo", stock_contado=4).status_code == 201  # 5
    fechas = {
        1: "2026-12-13 12:00+00",
        2: "2026-12-14 04:59:59+00",  # 13/12 23:59:59 en Panamá
        3: "2026-12-14 05:00:00+00",  # 14/12 00:00:00 en Panamá
        4: "2026-12-15 04:59:59+00",  # 14/12 23:59:59
        5: "2026-12-15 05:00:00+00",  # 15/12 00:00:00
    }
    with motor.begin() as conexion:
        for id_, fecha in fechas.items():
            conexion.execute(
                text("UPDATE movimientos_inventario SET fecha = :f WHERE id = :id"),
                {"f": fecha, "id": id_},
            )
    return {"a": a["id"], "b": b["id"]}


def ids(respuesta_json):
    return [m["id"] for m in respuesta_json["items"]]


def test_el_listado_va_del_mas_reciente_al_mas_antiguo_y_la_fecha_sale_en_panama(
    api, admin, historial
):
    cuerpo = movimientos(api, admin)

    assert ids(cuerpo) == [5, 4, 3, 2, 1]
    assert (cuerpo["total"], cuerpo["pagina"], cuerpo["tamano"]) == (5, 1, 20)
    assert [m["fecha"] for m in cuerpo["items"]] == [
        "2026-12-15T00:00:00-05:00",
        "2026-12-14T23:59:59-05:00",
        "2026-12-14T00:00:00-05:00",
        "2026-12-13T23:59:59-05:00",
        "2026-12-13T07:00:00-05:00",
    ]


def test_la_fecha_sale_en_hora_de_panama_sin_importar_la_zona_de_la_conexion():
    utc = datetime(2026, 12, 14, 20, 30, tzinfo=UTC)

    assert TypeAdapter(FechaHoraSalida).dump_python(utc, mode="json") == "2026-12-14T15:30:00-05:00"


def test_ca_m6_06_las_fechas_son_dias_de_panama_e_inclusivas(api, admin, historial):
    # El día 14 de Panamá va de 05:00 UTC del 14 a 04:59:59 UTC del 15.
    assert ids(movimientos(api, admin, "?desde=2026-12-14&hasta=2026-12-14")) == [4, 3]
    assert ids(movimientos(api, admin, "?desde=2026-12-14")) == [5, 4, 3]
    assert ids(movimientos(api, admin, "?hasta=2026-12-13")) == [2, 1]
    assert ids(movimientos(api, admin, "?desde=2026-12-13&hasta=2026-12-15")) == [5, 4, 3, 2, 1]
    assert ids(movimientos(api, admin, "?desde=2026-12-16")) == []


def test_ca_m6_06_filtros_combinados_con_total_y_paginas_correctos(api, admin, historial):
    a, b = historial["a"], historial["b"]

    assert ids(movimientos(api, admin, f"?variante_id={a}")) == [4, 3, 1]
    assert ids(movimientos(api, admin, "?tipo=ajuste_conteo")) == [5]
    assert ids(movimientos(api, admin, "?usuario_id=2")) == [5, 4]
    combinado = movimientos(api, admin, f"?usuario_id=2&variante_id={a}&desde=2026-12-14")
    assert ids(combinado) == [4]
    assert combinado["total"] == 1
    pagina = movimientos(api, admin, f"?variante_id={a}&tamano=2&pagina=2")
    assert (ids(pagina), pagina["total"], pagina["pagina"], pagina["tamano"]) == ([1], 3, 2, 2)
    assert movimientos(api, admin, f"?variante_id={b}&tamano=1")["total"] == 2
    vacia = movimientos(api, admin, "?pagina=9")
    assert (vacia["items"], vacia["total"]) == ([], 5)


def test_fechas_extremas_o_invertidas_no_dan_500(api, admin, historial):
    assert movimientos(api, admin, "?desde=0001-01-01&hasta=9999-12-31")["total"] == 5
    assert movimientos(api, admin, "?desde=9999-12-31")["total"] == 0
    assert movimientos(api, admin, "?hasta=0001-01-01")["total"] == 0
    assert movimientos(api, admin, "?desde=2026-12-14&hasta=2026-12-14")["total"] == 2

    invertida = api.get(f"{RUTA_MOVIMIENTOS}?desde=2026-12-15&hasta=2026-12-14", headers=admin)
    assert invertida.status_code == 422
    assert campos(invertida) == ["hasta"]


CONSULTAS_INVALIDAS = [
    "?desde=14-12-2026",
    "?desde=2026-02-30",
    "?hasta=ayer",
    "?tipo=otro",
    "?variante_id=0",
    "?variante_id=2147483648",
    "?usuario_id=abc",
    "?tamano=101",
    "?pagina=0",
]


def test_filtros_invalidos_dan_422(api, admin):
    for consulta in CONSULTAS_INVALIDAS:
        assert api.get(f"{RUTA_MOVIMIENTOS}{consulta}", headers=admin).status_code == 422, consulta


def test_el_listado_no_hace_una_consulta_por_fila(api, admin, motor, historial):
    una_fila = contar_selects(motor, lambda: api.get(f"{RUTA_MOVIMIENTOS}?tamano=1", headers=admin))
    cinco = contar_selects(motor, lambda: api.get(RUTA_MOVIMIENTOS, headers=admin))

    assert cinco == una_fila


# ---------- La base rechaza lo que las reglas prohíben (CA-M6-03, CA-M6-08) ----------


def insertar(
    motor, tipo="ajuste_dano", cantidad=-1, motivo="x", usuario="1", resultante=0, **origen
):
    columnas = {"venta_id": None, "compra_id": None, "devolucion_id": None, **origen}
    with motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad, "
                "stock_resultante, motivo, venta_id, compra_id, devolucion_id) "
                f"VALUES (1, {usuario}, :tipo, :cantidad, :resultante, :motivo, "
                ":venta_id, :compra_id, :devolucion_id)"
            ),
            {"tipo": tipo, "cantidad": cantidad, "resultante": resultante, "motivo": motivo}
            | columnas,
        )


@pytest.fixture
def base_con_variante(motor, variante):
    """La base de pruebas con la variante 1, el usuario 1, la compra, la venta y la devolución 1.

    La compra, la venta y la devolución existen para que `compra_id = 1`, `venta_id = 1` y
    `devolucion_id = 1` pasen las claves foráneas (migraciones 0004, 0005 y 0007) y las filas
    inválidas fallen por el CHECK de origen que se quiere probar, no por la clave foránea.
    """
    with motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO ventas (usuario_id, subtotal, descuento_total, base_imponible, "
                "itbms_pct, itbms, total) VALUES (1, 0, 0, 0, 7, 0, 0)"
            )
        )
        conexion.execute(text("INSERT INTO proveedores (nombre) VALUES ('P')"))
        conexion.execute(
            text("INSERT INTO compras (proveedor_id, usuario_id, total) VALUES (1, 1, 0)")
        )
        conexion.execute(
            text(
                "INSERT INTO devoluciones (venta_id, usuario_id, motivo, monto_base, monto_itbms, "
                "monto_reembolso) VALUES (1, 1, 'Prueba', 0, 0, 0)"
            )
        )
    return motor


FILAS_INVALIDAS = [
    {"tipo": "venta", "cantidad": -1},  # venta sin venta_id
    {"tipo": "entrada_compra", "cantidad": 1, "venta_id": 1},  # origen equivocado
    {"tipo": "entrada_compra", "cantidad": 1},  # sin compra_id
    {"tipo": "devolucion", "cantidad": 1},  # sin devolucion_id
    {"tipo": "devolucion", "cantidad": 1, "devolucion_id": 1, "venta_id": 1},  # dos orígenes
    {"tipo": "venta", "cantidad": -1, "venta_id": 1, "compra_id": 1},
    {"tipo": "ajuste_dano", "cantidad": -1, "venta_id": 1},  # un ajuste no lleva origen
    {"tipo": "ajuste_conteo", "cantidad": 1, "compra_id": 1},
    {"tipo": "inventario_inicial", "cantidad": 1, "devolucion_id": 1},
    {"tipo": "ajuste_dano", "cantidad": 1},  # signo contrario al del tipo
    {"tipo": "venta", "cantidad": 1, "venta_id": 1},
    {"tipo": "devolucion", "cantidad": -1, "devolucion_id": 1},
    {"tipo": "inventario_inicial", "cantidad": -1},
    {"tipo": "ajuste_conteo", "cantidad": 0},
    {"tipo": "ajuste_dano", "cantidad": 0},
    {"tipo": "otro", "cantidad": 1},
    {"tipo": "ajuste_dano", "cantidad": -1, "resultante": -1},  # stock negativo
    {"motivo": ""},
    {"motivo": "   "},
    {"motivo": "\t\n \r"},
    {"usuario": "NULL"},
    {"usuario": "999"},
]


def test_la_base_rechaza_movimientos_invalidos(base_con_variante):
    for fila in FILAS_INVALIDAS:
        with pytest.raises(IntegrityError):
            insertar(base_con_variante, **fila)


FILAS_VALIDAS = [
    {"tipo": "venta", "cantidad": -1, "venta_id": 1},
    {"tipo": "entrada_compra", "cantidad": 1, "compra_id": 1},
    {"tipo": "devolucion", "cantidad": 1, "devolucion_id": 1},
    {"tipo": "ajuste_conteo", "cantidad": 3},
    {"tipo": "ajuste_conteo", "cantidad": -3},
    {"tipo": "ajuste_extravio", "cantidad": -1},
    {"tipo": "inventario_inicial", "cantidad": 1, "motivo": " a "},
]


def test_la_base_acepta_movimientos_validos(base_con_variante):
    for fila in FILAS_VALIDAS:
        insertar(base_con_variante, **fila)


# ---------- El servicio de inventario ----------


def cambio(variante_id, cantidad, tipo=TipoMovimiento.AJUSTE_DANO, motivo="Prueba", **origen):
    return Cambio(variante_id, tipo, cantidad, motivo, **origen)


def aplicar(motor, usuario_id, cambios, confirmar=True):
    """Corre el servicio en su propia sesión, como lo haría una venta."""
    with Session(motor, expire_on_commit=False) as sesion:
        try:
            return inventario.aplicar_movimientos(sesion, usuario_id, cambios)
        finally:
            if confirmar:
                sesion.commit()  # aunque falle: lo ya cambiado en memoria no debe llegar a la base


def stocks(motor):
    with motor.connect() as conexion:
        return dict(conexion.execute(text("SELECT id, stock FROM variantes ORDER BY id")).all())


def test_varios_articulos_en_una_llamada_con_su_origen(motor, usuario_id, tres_variantes):
    with motor.begin() as conexion:  # la venta 1 y la devolución 1 deben existir (claves foráneas)
        conexion.execute(
            text(
                "INSERT INTO ventas (usuario_id, subtotal, descuento_total, base_imponible, "
                "itbms_pct, itbms, total) VALUES (1, 0, 0, 0, 7, 0, 0)"
            )
        )
        conexion.execute(
            text(
                "INSERT INTO devoluciones (venta_id, usuario_id, motivo, monto_base, monto_itbms, "
                "monto_reembolso) VALUES (1, 1, 'Prueba', 0, 0, 0)"
            )
        )
    movs = aplicar(
        motor,
        usuario_id,
        [
            cambio(3, -1, TipoMovimiento.VENTA, "Venta #1", venta_id=1),
            cambio(1, -2, TipoMovimiento.VENTA, "Venta #1", venta_id=1),
            cambio(2, 4, TipoMovimiento.DEVOLUCION, "Devolución #1", devolucion_id=1),
        ],
    )

    assert [m.variante_id for m in movs] == [3, 1, 2]  # mismo orden que se pidió
    assert [m.stock_resultante for m in movs] == [0, 3, 9]
    assert stocks(motor) == {1: 3, 2: 9, 3: 0}
    verificar_stock_igual_a_movimientos(motor)


def test_sin_stock_informa_todos_los_faltantes_y_no_cambia_nada(motor, usuario_id, tres_variantes):
    with pytest.raises(ErrorApi) as error:
        aplicar(
            motor,
            usuario_id,
            [cambio(3, -2), cambio(1, -1), cambio(2, -9)],  # 3 y 2 no alcanzan; 1 sí
        )

    assert (error.value.status, error.value.codigo) == (409, "STOCK_INSUFICIENTE")
    assert error.value.detalle == [
        {"variante_id": 2, "sku": "V-2", "solicitado": 9, "disponible": 5},
        {"variante_id": 3, "sku": "V-3", "solicitado": 2, "disponible": 1},
    ]
    assert stocks(motor) == {1: 5, 2: 5, 3: 1}  # tampoco bajó la variante 1
    verificar_stock_igual_a_movimientos(motor)
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT count(*) FROM movimientos_inventario")) == 3


def test_una_variante_repetida_en_la_llamada_se_rechaza(motor, usuario_id, tres_variantes):
    with pytest.raises(ErrorApi) as error:
        aplicar(motor, usuario_id, [cambio(1, -1), cambio(1, -2)])

    assert error.value.status == 422
    assert stocks(motor)[1] == 5
    verificar_stock_igual_a_movimientos(motor)


def test_variante_inexistente_o_lista_vacia_no_cambia_nada(motor, usuario_id, tres_variantes):
    with pytest.raises(ErrorApi) as error:
        aplicar(motor, usuario_id, [cambio(1, -1), cambio(999, -1)])
    assert (error.value.status, error.value.detalle) == (404, {"recurso": "variante", "id": 999})

    with pytest.raises(ErrorApi) as error:
        aplicar(motor, usuario_id, [])
    assert error.value.status == 422

    assert stocks(motor) == {1: 5, 2: 5, 3: 1}
    verificar_stock_igual_a_movimientos(motor)


def test_ca_m6_03_el_servicio_rechaza_un_motivo_vacio_o_invalido(motor, usuario_id, tres_variantes):
    for motivo in ["", "   ", "\t\n", "a\x00b", "\ud800", "x" * 201]:
        with pytest.raises(ErrorApi) as error:
            aplicar(motor, usuario_id, [cambio(1, -1, motivo=motivo)])

        assert error.value.status == 422, motivo
    assert stocks(motor)[1] == 5
    verificar_stock_igual_a_movimientos(motor)


def test_el_servicio_acepta_un_motivo_de_200_caracteres_y_lo_recorta(
    motor, usuario_id, tres_variantes
):
    (movimiento,) = aplicar(motor, usuario_id, [cambio(1, -1, motivo=" " + "x" * 200 + " ")])

    assert movimiento.motivo == "x" * 200
    verificar_stock_igual_a_movimientos(motor)


def test_el_servicio_no_confirma_la_transaccion(motor, usuario_id, tres_variantes):
    aplicar(motor, usuario_id, [cambio(1, -1)], confirmar=False)  # la sesión se cierra sin commit

    assert stocks(motor)[1] == 5
    verificar_stock_igual_a_movimientos(motor)


def test_un_stock_resultante_fuera_de_rango_da_422_no_500(
    motor, usuario_id, crear_producto, crear_variante
):
    maxima = crear_variante(crear_producto()["id"], stock_inicial=ID_MAXIMO)

    with pytest.raises(ErrorApi) as error:
        aplicar(
            motor,
            usuario_id,
            [cambio(maxima["id"], 1, TipoMovimiento.ENTRADA_COMPRA, compra_id=1)],
        )

    assert error.value.status == 422
    assert stocks(motor)[maxima["id"]] == ID_MAXIMO
    verificar_stock_igual_a_movimientos(motor)


def test_el_servicio_lee_el_stock_bloqueado_y_no_el_que_la_sesion_ya_tenia(
    motor, usuario_id, variante
):
    with Session(motor, expire_on_commit=False) as sesion:
        recordada = sesion.get(Variante, 1)  # la sesión recuerda stock 5
        assert recordada.stock == 5
        aplicar(motor, usuario_id, [cambio(1, -3)])  # otra transacción lo deja en 2

        # Con 5 alcanzaría; con el stock real (2), no.
        with pytest.raises(ErrorApi) as error:
            ajuste = AjusteCrear(variante_id=1, tipo="dano", cantidad=3, motivo="Daño")
            inventario.ajustar_inventario(sesion, usuario_id, ajuste)
        assert error.value.detalle[0]["disponible"] == 2

        # Un conteo de 2 coincide con el stock real.
        with pytest.raises(ErrorApi) as error:
            conteo = AjusteCrear(variante_id=1, tipo="conteo", stock_contado=2, motivo="Conteo")
            inventario.ajustar_inventario(sesion, usuario_id, conteo)
        assert error.value.codigo == "SIN_DIFERENCIA"
    verificar_stock_igual_a_movimientos(motor)


def test_el_conteo_calcula_la_diferencia_con_el_stock_bloqueado(motor, usuario_id, variante):
    """Un conteo de 4 con stock real 2 es +2, aunque la sesión creyera que había 5."""
    with Session(motor, expire_on_commit=False) as sesion:
        recordada = sesion.get(Variante, 1)
        assert recordada.stock == 5
        aplicar(motor, usuario_id, [cambio(1, -3)])

        mov = inventario.ajustar_inventario(
            sesion,
            usuario_id,
            AjusteCrear(variante_id=1, tipo="conteo", stock_contado=4, motivo="Conteo"),
        )
        sesion.commit()

    assert (mov.cantidad, mov.stock_resultante) == (2, 4)
    verificar_stock_igual_a_movimientos(motor)


# ---------- Concurrencia ----------


def ajuste_de_una_unidad(sesion, usuario_id):
    inventario.ajustar_inventario(
        sesion, usuario_id, AjusteCrear(variante_id=1, tipo="dano", cantidad=1, motivo="Daño")
    )


def test_dos_ajustes_por_la_ultima_unidad_uno_gana_y_el_otro_da_stock_insuficiente(
    motor, usuario_id, crear_producto, crear_variante
):
    crear_variante(crear_producto()["id"], stock_inicial=1)

    resultado = _competir(
        motor,
        lambda s: ajuste_de_una_unidad(s, usuario_id),
        lambda s: ajuste_de_una_unidad(s, usuario_id),
    )

    assert resultado == {"codigo": "STOCK_INSUFICIENTE", "sesion_util": True}
    assert stocks(motor) == {1: 0}
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT count(*) FROM movimientos_inventario")) == 2
    verificar_stock_igual_a_movimientos(motor)


def test_dos_llamadas_con_las_variantes_en_orden_opuesto_no_se_bloquean_entre_si(
    motor, usuario_id, crear_producto, crear_variante
):
    producto = crear_producto()
    for n in (1, 2, 3):
        crear_variante(producto["id"], sku=f"V-{n}", talla=str(n), stock_inicial=100)
    errores = []

    def correr(ids, barrera):
        try:
            barrera.wait(timeout=10)
            aplicar(motor, usuario_id, [cambio(i, -1) for i in ids])
        except Exception as error:  # noqa: BLE001 - se informa al terminar
            errores.append(error)

    for _ in range(25):
        barrera = threading.Barrier(2)
        hilos = [
            threading.Thread(target=correr, args=([1, 2, 3], barrera)),
            threading.Thread(target=correr, args=([3, 2, 1], barrera)),
        ]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(timeout=20)
        assert not any(hilo.is_alive() for hilo in hilos), "se quedaron esperando (bloqueo)"

    assert errores == []
    assert stocks(motor) == {1: 50, 2: 50, 3: 50}
    verificar_stock_igual_a_movimientos(motor)


def test_ajustes_mezclados_y_concurrentes_mantienen_stock_igual_a_movimientos(
    api, admin, motor, usuario_id, crear_producto, crear_variante
):
    variante = crear_variante(crear_producto()["id"], stock_inicial=20)
    resultados = []

    def descontar():
        with Session(motor, expire_on_commit=False) as sesion:
            try:
                ajuste_de_una_unidad(sesion, usuario_id)
                sesion.commit()
                resultados.append("ok")
            except ErrorApi as error:
                resultados.append(error.codigo)

    hilos = [threading.Thread(target=descontar) for _ in range(25)]
    for hilo in hilos:
        hilo.start()
    ajustar(api, admin, variante["id"], "conteo", "Conteo", stock_contado=30)
    for hilo in hilos:
        hilo.join(timeout=20)

    assert resultados.count("ok") + resultados.count("STOCK_INSUFICIENTE") == 25
    verificar_stock_igual_a_movimientos(motor)


# ---------- Hallazgos del advisor ----------


def test_un_motivo_con_un_espacio_invisible_raro_no_da_500(api, admin, variante):
    """U+180E: Python no lo toma como espacio y PostgreSQL, según el idioma, sí."""
    assert ajustar(api, admin, variante["id"], cantidad=1, motivo="\u180e").status_code == 201


def test_editar_una_variante_no_cambia_su_stock_ni_crea_movimientos(
    api, admin, motor, crear_producto, crear_variante
):
    creada = crear_variante(crear_producto()["id"], stock_inicial=5)

    respuesta = api.patch(
        f"/api/variantes/{creada['id']}", json={"stock_minimo": 2, "color": "gris"}, headers=admin
    )

    assert respuesta.json()["stock"] == 5
    guardada = api.get(f"/api/variantes/{creada['id']}", headers=admin).json()
    assert (guardada["stock_minimo"], guardada["color"], guardada["stock"]) == (2, "gris", 5)
    assert movimientos(api, admin)["total"] == 1
    verificar_stock_igual_a_movimientos(motor)


@pytest.mark.parametrize(
    ("tipo", "cantidad", "origen"),
    [
        (TipoMovimiento.VENTA, 1, {"venta_id": 1}),  # una venta no suma
        (TipoMovimiento.ENTRADA_COMPRA, -1, {"compra_id": 1}),  # una compra no resta
        (TipoMovimiento.AJUSTE_CONTEO, 0, {}),
        (TipoMovimiento.VENTA, -1, {}),  # falta su origen
        (TipoMovimiento.DEVOLUCION, 1, {"venta_id": 1}),  # origen de otro tipo
        (TipoMovimiento.AJUSTE_DANO, -1, {"venta_id": 1}),  # un ajuste no tiene origen
    ],
)
def test_un_cambio_con_signo_u_origen_incorrecto_no_se_puede_construir(tipo, cantidad, origen):
    with pytest.raises(ValueError):
        Cambio(1, tipo, cantidad, "Prueba", **origen)
