"""Promociones (RN-17 a RN-19, CA-M5-01 a CA-M5-08): rutas, vigencia, elección y venta.

Todas usan promociones reales en PostgreSQL y el reloj inyectado (`reloj` de conftest): ninguna
sustituye `buscar_promocion`. La tienda de `tienda` tiene dos variantes: la 1 es una camiseta
(categoría Camisetas, 20.00, costo 9.00) y la 2 un jean (categoría Jeans, 45.50, costo 22.00).
"""

import threading
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError

from app import reloj as reloj_app
from app.models import Promocion
from app.services import promociones
from app.services.ventas import buscar_promocion
from tests.test_ventas import art, calcular, sin_costos, stocks, vender

RUTA = "/api/promociones"
D = Decimal


def codigo(respuesta):
    return respuesta.json()["error"]["codigo"]


def campos(respuesta):
    return [problema["campo"] for problema in respuesta.json()["error"]["detalle"]]


def cat(tienda, producto="camiseta"):
    return tienda[producto]["categoria"]["id"]


def camiseta(respuesta):
    return respuesta.json()["articulos"][0]


# ---------- El reloj (RN-17): "hoy" en Panamá ----------


@pytest.mark.parametrize(
    ("instante", "dia"),
    [
        # Panamá es UTC-5: sus 23:59 todavía son el día anterior, y sus 00:00 ya son el siguiente.
        (datetime(2026, 12, 20, 4, 59, 59, tzinfo=UTC), date(2026, 12, 19)),
        (datetime(2026, 12, 20, 5, 0, 0, tzinfo=UTC), date(2026, 12, 20)),
        (datetime(2026, 12, 20, 23, 59, 59, tzinfo=UTC), date(2026, 12, 20)),
        (datetime(2026, 12, 21, 0, 0, 0, tzinfo=UTC), date(2026, 12, 20)),  # en UTC ya es el 21
        (datetime(2027, 1, 1, 4, 59, 59, tzinfo=UTC), date(2026, 12, 31)),
        (datetime(2027, 1, 1, 5, 0, 0, tzinfo=UTC), date(2027, 1, 1)),
    ],
)
def test_hoy_es_el_dia_de_panama_y_no_el_de_utc(reloj, instante, dia):
    reloj(instante)

    assert reloj_app.hoy() == dia


def test_el_reloj_acepta_una_fecha_y_hoy_sigue_siendo_ese_dia(reloj):
    reloj("2026-12-25")

    assert reloj_app.hoy() == date(2026, 12, 25)


# ---------- POST /api/promociones ----------


def test_crear_una_promocion_de_categoria_devuelve_el_objeto_de_api_md(api, admin, motor, tienda):
    respuesta = api.post(
        RUTA,
        json={
            "nombre": "  Camisetas 10 %  ",
            "descuento_pct": "10",
            "fecha_inicio": "2026-12-01",
            "fecha_fin": "2026-12-31",
            "categoria_id": cat(tienda),
        },
        headers=admin,
    )

    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json() == {
        "id": 1,
        "nombre": "Camisetas 10 %",
        "descuento_pct": "10.00",
        "fecha_inicio": "2026-12-01",
        "fecha_fin": "2026-12-31",
        "categoria": {"id": cat(tienda), "nombre": "Camisetas"},
        "activa": True,
        "vigente": True,
    }
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT creado_por FROM promociones")) == 1  # el del token


def test_sin_categoria_es_una_promocion_de_temporada(api, admin, crear_promocion):
    assert crear_promocion("Temporada")["categoria"] is None
    explicita = api.post(
        RUTA,
        json={
            "nombre": "Otra",
            "descuento_pct": "5",
            "fecha_inicio": "2026-12-01",
            "fecha_fin": "2026-12-31",
            "categoria_id": None,
        },
        headers=admin,
    )
    assert explicita.status_code == 201
    assert explicita.json()["categoria"] is None


def test_creado_por_sale_del_token_y_no_se_puede_enviar(api, admin, vendedor, motor):
    # El segundo usuario (vendedor) existe; el administrador es el usuario 1.
    api.get("/api/auth/yo", headers=vendedor)
    cuerpo = {
        "nombre": "P",
        "descuento_pct": "5",
        "fecha_inicio": "2026-12-01",
        "fecha_fin": "2026-12-31",
    }

    rechazada = api.post(RUTA, json={**cuerpo, "creado_por": 2}, headers=admin)

    assert rechazada.status_code == 422
    assert campos(rechazada) == ["creado_por"]
    assert api.post(RUTA, json=cuerpo, headers=admin).status_code == 201
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT creado_por FROM promociones")) == 1


@pytest.mark.parametrize("pct", ["0.01", "100", "100.00", "99.99", "0.5"])
def test_porcentajes_validos(api, admin, crear_promocion, pct):
    assert crear_promocion(pct=pct)["descuento_pct"] == f"{D(pct):.2f}"


@pytest.mark.parametrize(
    "pct", ["0", "0.00", "-1", "100.01", "101", "1000", "10.123", "abc", "", "1e1", "10,5", " ", 10]
)
def test_un_porcentaje_fuera_de_0_a_100_o_con_mas_de_2_decimales_da_422(api, admin, motor, pct):
    respuesta = api.post(
        RUTA,
        json={
            "nombre": "P",
            "descuento_pct": pct,
            "fecha_inicio": "2026-12-01",
            "fecha_fin": "2026-12-31",
        },
        headers=admin,
    )

    assert respuesta.status_code == 422
    assert campos(respuesta) == ["descuento_pct"]
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT count(*) FROM promociones")) == 0


def test_ca_m5_07_una_promocion_con_fecha_fin_anterior_a_fecha_inicio_da_422(
    api, admin, motor, tienda
):
    respuesta = api.post(
        RUTA,
        json={
            "nombre": "Al revés",
            "descuento_pct": "10",
            "fecha_inicio": "2026-12-31",
            "fecha_fin": "2026-12-30",
            "categoria_id": cat(tienda),
        },
        headers=admin,
    )

    assert respuesta.status_code == 422
    assert codigo(respuesta) == "VALIDACION_FALLIDA"
    assert campos(respuesta) == ["fecha_fin"]
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT count(*) FROM promociones")) == 0


def test_una_promocion_de_un_solo_dia_es_valida(api, admin, crear_promocion):
    promocion = crear_promocion(inicio="2026-12-14", fin="2026-12-14")

    assert promocion["vigente"] is True  # hoy (14/12/2026) es el primero y el último día


def test_una_promocion_puede_llegar_al_ultimo_dia_del_calendario(crear_promocion):
    assert crear_promocion(fin="9999-12-31")["fecha_fin"] == "9999-12-31"


@pytest.mark.parametrize(
    "cambio",
    [
        {"nombre": ""},
        {"nombre": "   "},
        {"nombre": "x" * 101},
        {"nombre": "a\x00b"},
        {"nombre": None},
        {"nombre": 5},
        {"fecha_inicio": "2026-13-01"},
        {"fecha_inicio": "2026-02-30"},
        {"fecha_inicio": "20261201"},
        {"fecha_inicio": "2026-12-01T00:00:00"},
        {"fecha_inicio": 20261201},
        {"fecha_inicio": None},
        {"fecha_fin": "ayer"},
        {"fecha_fin": None},
        {"categoria_id": 0},
        {"categoria_id": "1"},
        {"categoria_id": 1.0},
        {"categoria_id": True},
        {"categoria_id": 2_147_483_648},
        {"descuento_pct": None},
        {"vigente": True},  # lo calcula el servidor
        {"id": 5},
        {"activa": True},  # al crear siempre queda activa
        {"descuento": "10"},
    ],
)
def test_un_cuerpo_invalido_da_422_y_no_guarda_nada(api, admin, motor, cambio):
    cuerpo = {
        "nombre": "P",
        "descuento_pct": "10",
        "fecha_inicio": "2026-12-01",
        "fecha_fin": "2026-12-31",
        **cambio,
    }

    respuesta = api.post(RUTA, json=cuerpo, headers=admin)

    assert respuesta.status_code == 422, respuesta.text
    assert codigo(respuesta) == "VALIDACION_FALLIDA"
    assert campos(respuesta) == list(cambio)
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT count(*) FROM promociones")) == 0


@pytest.mark.parametrize("faltante", ["nombre", "descuento_pct", "fecha_inicio", "fecha_fin"])
def test_faltar_un_campo_obligatorio_da_422(api, admin, faltante):
    cuerpo = {
        "nombre": "P",
        "descuento_pct": "10",
        "fecha_inicio": "2026-12-01",
        "fecha_fin": "2026-12-31",
    }
    del cuerpo[faltante]

    respuesta = api.post(RUTA, json=cuerpo, headers=admin)

    assert respuesta.status_code == 422
    assert campos(respuesta) == [faltante]


def test_una_categoria_inexistente_da_404_igual_que_productos(api, admin, motor, crear_promocion):
    cuerpo = {
        "nombre": "P",
        "descuento_pct": "10",
        "fecha_inicio": "2026-12-01",
        "fecha_fin": "2026-12-31",
        "categoria_id": 999,
    }

    respuesta = api.post(RUTA, json=cuerpo, headers=admin)

    assert respuesta.status_code == 404
    assert codigo(respuesta) == "NO_ENCONTRADO"
    assert respuesta.json()["error"]["detalle"] == {"recurso": "categoria", "id": 999}
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT count(*) FROM promociones")) == 0


def test_el_cuerpo_que_no_es_un_objeto_da_422(api, admin):
    for contenido in ("[]", "5", "null", "{no es json"):
        respuesta = api.post(
            RUTA, content=contenido, headers={**admin, "Content-Type": "application/json"}
        )
        assert respuesta.status_code == 422


# ---------- PATCH /api/promociones/{id} ----------


def test_patch_cambia_solo_lo_que_se_envia_y_no_hay_delete(api, admin, tienda, crear_promocion):
    promocion = crear_promocion("Vieja", "10", categoria_id=cat(tienda))

    respuesta = api.patch(
        f"{RUTA}/{promocion['id']}",
        json={"nombre": "Nueva", "descuento_pct": "12.5"},
        headers=admin,
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {
        **promocion,
        "nombre": "Nueva",
        "descuento_pct": "12.50",
    }
    assert api.delete(f"{RUTA}/{promocion['id']}", headers=admin).status_code == 405


def test_patch_puede_desactivar_y_reactivar(api, admin, crear_promocion):
    promocion = crear_promocion()

    apagada = api.patch(f"{RUTA}/{promocion['id']}", json={"activa": False}, headers=admin)
    prendida = api.patch(f"{RUTA}/{promocion['id']}", json={"activa": True}, headers=admin)

    assert (apagada.json()["activa"], apagada.json()["vigente"]) == (False, False)
    assert (prendida.json()["activa"], prendida.json()["vigente"]) == (True, True)


def test_patch_valida_las_fechas_contra_lo_ya_guardado(api, admin, motor, crear_promocion):
    promocion = crear_promocion(inicio="2026-12-10", fin="2026-12-20")
    url = f"{RUTA}/{promocion['id']}"

    solo_fin_antes = api.patch(url, json={"fecha_fin": "2026-12-09"}, headers=admin)
    solo_inicio_despues = api.patch(url, json={"fecha_inicio": "2026-12-21"}, headers=admin)
    invertidas = api.patch(
        url, json={"fecha_inicio": "2026-12-15", "fecha_fin": "2026-12-14"}, headers=admin
    )

    for respuesta in (solo_fin_antes, solo_inicio_despues, invertidas):
        assert respuesta.status_code == 422, respuesta.text
        assert campos(respuesta) == ["fecha_fin"]
    with motor.connect() as conexion:
        fila = conexion.execute(text("SELECT fecha_inicio, fecha_fin FROM promociones")).one()
    assert tuple(fila) == (date(2026, 12, 10), date(2026, 12, 20))  # nada cambió


def test_patch_acepta_fechas_nuevas_que_juntas_son_validas(api, admin, crear_promocion):
    promocion = crear_promocion(inicio="2026-12-10", fin="2026-12-20")
    url = f"{RUTA}/{promocion['id']}"

    # Mover las dos fechas a la vez: cada una sola sería inválida contra lo guardado.
    movidas = api.patch(
        url, json={"fecha_inicio": "2027-01-05", "fecha_fin": "2027-01-10"}, headers=admin
    )
    un_dia = api.patch(url, json={"fecha_fin": "2027-01-05"}, headers=admin)

    assert movidas.status_code == 200
    assert (movidas.json()["fecha_inicio"], movidas.json()["fecha_fin"]) == (
        "2027-01-05",
        "2027-01-10",
    )
    assert un_dia.status_code == 200  # fin == inicio vale
    assert un_dia.json()["vigente"] is False  # ya no cubre el 14/12/2026


def test_patch_con_categoria_null_la_vuelve_de_temporada_y_con_id_la_cambia(
    api, admin, tienda, crear_promocion
):
    promocion = crear_promocion(categoria_id=cat(tienda))
    url = f"{RUTA}/{promocion['id']}"

    temporada = api.patch(url, json={"categoria_id": None}, headers=admin)
    de_jeans = api.patch(url, json={"categoria_id": cat(tienda, "jean")}, headers=admin)

    assert temporada.status_code == 200
    assert temporada.json()["categoria"] is None
    assert de_jeans.json()["categoria"] == {"id": cat(tienda, "jean"), "nombre": "Jeans"}


def test_patch_sin_categoria_en_el_cuerpo_no_la_toca(api, admin, tienda, crear_promocion):
    promocion = crear_promocion(categoria_id=cat(tienda))

    respuesta = api.patch(f"{RUTA}/{promocion['id']}", json={"nombre": "Otro"}, headers=admin)

    assert respuesta.json()["categoria"]["id"] == cat(tienda)


def test_patch_con_categoria_inexistente_da_404_y_no_cambia_nada(api, admin, crear_promocion):
    promocion = crear_promocion()

    respuesta = api.patch(
        f"{RUTA}/{promocion['id']}", json={"nombre": "X", "categoria_id": 999}, headers=admin
    )

    assert respuesta.status_code == 404
    assert respuesta.json()["error"]["detalle"] == {"recurso": "categoria", "id": 999}
    assert api.get(RUTA, headers=admin).json()["items"][0]["nombre"] == "Promo"


@pytest.mark.parametrize(
    "cuerpo",
    [
        {},
        {"nombre": None},
        {"nombre": ""},
        {"descuento_pct": "0"},
        {"descuento_pct": "100.01"},
        {"descuento_pct": 10},
        {"descuento_pct": None},
        {"fecha_inicio": None},
        {"fecha_fin": None},
        {"activa": None},
        {"activa": "si"},
        {"activa": 1},
        {"categoria_id": 0},
        {"vigente": False},
        {"id": 9},
        {"creado_por": 1},
        {"creado_en": "2026-12-14"},
    ],
)
def test_patch_invalido_da_422(api, admin, crear_promocion, cuerpo):
    promocion = crear_promocion()

    respuesta = api.patch(f"{RUTA}/{promocion['id']}", json=cuerpo, headers=admin)

    assert respuesta.status_code == 422, respuesta.text
    assert api.get(RUTA, headers=admin).json()["items"][0] == promocion


@pytest.mark.parametrize("promocion_id", ["999", "0", "2147483648", "-1"])
def test_patch_de_una_promocion_inexistente_da_404(api, admin, promocion_id):
    respuesta = api.patch(f"{RUTA}/{promocion_id}", json={"nombre": "X"}, headers=admin)

    assert respuesta.status_code == 404
    assert respuesta.json()["error"]["detalle"]["recurso"] == "promocion"


def test_patch_con_un_id_que_no_es_numero_da_422(api, admin):
    assert api.patch(f"{RUTA}/abc", json={"nombre": "X"}, headers=admin).status_code == 422


# ---------- Permisos (CA-M5-06, RN-02) ----------


def test_ca_m5_06_el_vendedor_no_crea_ni_edita_ni_lista_pero_si_ve_las_vigentes(
    api, admin, vendedor, motor, tienda, crear_promocion
):
    promocion = crear_promocion("Camisetas", "10", categoria_id=cat(tienda))
    cuerpo = {
        "nombre": "P",
        "descuento_pct": "10",
        "fecha_inicio": "2026-12-01",
        "fecha_fin": "2026-12-31",
    }

    creada = api.post(RUTA, json=cuerpo, headers=vendedor)
    editada = api.patch(f"{RUTA}/{promocion['id']}", json={"activa": False}, headers=vendedor)
    listada = api.get(RUTA, headers=vendedor)
    vigentes = api.get(f"{RUTA}/vigentes", headers=vendedor)

    assert [r.status_code for r in (creada, editada, listada)] == [403, 403, 403]
    assert codigo(creada) == "PERMISO_DENEGADO"
    assert vigentes.status_code == 200
    assert vigentes.json() == [promocion]
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT count(*) FROM promociones")) == 1
        assert conexion.scalar(text("SELECT activa FROM promociones")) is True
    assert api.get(f"{RUTA}/vigentes", headers=admin).status_code == 200


def test_el_vendedor_no_recibe_costos_en_las_promociones(api, vendedor, crear_promocion):
    crear_promocion()

    respuestas = [api.get(f"{RUTA}/vigentes", headers=vendedor)]

    for respuesta in respuestas:
        sin_costos(respuesta.text)


def test_sin_token_todas_las_rutas_dan_401(api, crear_promocion):
    crear_promocion()
    llamadas = [
        api.get(RUTA),
        api.get(f"{RUTA}/vigentes"),
        api.post(RUTA, json={}),
        api.patch(f"{RUTA}/1", json={}),
    ]

    assert [r.status_code for r in llamadas] == [401, 401, 401, 401]
    assert {codigo(r) for r in llamadas} == {"NO_AUTENTICADO"}


# ---------- Listados: vigencia, filtros, paginación ----------


@pytest.fixture
def surtido(api, admin, tienda, crear_promocion):
    """Hoy es el 14/12/2026. 1 vigente de categoría, 2 vigente de temporada, 3 inactiva,
    4 ya vencida, 5 todavía no empieza."""
    crear_promocion("Camisetas", "10", categoria_id=cat(tienda))
    crear_promocion("Temporada", "5")
    crear_promocion("Apagada", "30")
    api.patch(f"{RUTA}/3", json={"activa": False}, headers=admin)
    crear_promocion("Vencida", "40", inicio="2026-11-01", fin="2026-12-13")
    crear_promocion("Futura", "50", inicio="2026-12-15", fin="2026-12-31")


def nombres(respuesta):
    cuerpo = respuesta.json()
    return [p["nombre"] for p in (cuerpo["items"] if isinstance(cuerpo, dict) else cuerpo)]


def test_vigentes_devuelve_solo_las_vigentes_hoy_la_de_mayor_descuento_primero(api, admin, surtido):
    respuesta = api.get(f"{RUTA}/vigentes", headers=admin)

    assert respuesta.status_code == 200
    assert nombres(respuesta) == ["Camisetas", "Temporada"]
    assert all(p["vigente"] and p["activa"] for p in respuesta.json())


def test_listar_devuelve_todas_paginadas_las_mas_recientes_primero(api, admin, surtido):
    respuesta = api.get(RUTA, headers=admin)

    assert respuesta.status_code == 200
    assert {k: v for k, v in respuesta.json().items() if k != "items"} == {
        "total": 5,
        "pagina": 1,
        "tamano": 20,
    }
    assert nombres(respuesta) == ["Futura", "Vencida", "Apagada", "Temporada", "Camisetas"]
    por_nombre = {p["nombre"]: p for p in respuesta.json()["items"]}
    assert {n: p["vigente"] for n, p in por_nombre.items()} == {
        "Camisetas": True,
        "Temporada": True,
        "Apagada": False,
        "Vencida": False,
        "Futura": False,
    }
    assert por_nombre["Apagada"]["activa"] is False and por_nombre["Vencida"]["activa"] is True


@pytest.mark.parametrize(
    ("consulta", "esperadas"),
    [
        ("activa=true", ["Futura", "Vencida", "Temporada", "Camisetas"]),
        ("activa=false", ["Apagada"]),
        ("vigente=true", ["Temporada", "Camisetas"]),
        ("vigente=false", ["Futura", "Vencida", "Apagada"]),
        ("activa=true&vigente=false", ["Futura", "Vencida"]),
        ("activa=false&vigente=true", []),
        ("activa=false&vigente=false", ["Apagada"]),
        ("activa=true&vigente=true", ["Temporada", "Camisetas"]),
    ],
)
def test_filtros_de_activa_y_vigente(api, admin, surtido, consulta, esperadas):
    respuesta = api.get(f"{RUTA}?{consulta}", headers=admin)

    assert nombres(respuesta) == esperadas
    assert respuesta.json()["total"] == len(esperadas)


def test_paginacion_del_listado(api, admin, surtido):
    primera = api.get(f"{RUTA}?pagina=1&tamano=2", headers=admin).json()
    ultima = api.get(f"{RUTA}?pagina=3&tamano=2", headers=admin).json()
    vacia = api.get(f"{RUTA}?pagina=4&tamano=2", headers=admin).json()

    assert (primera["total"], len(primera["items"])) == (5, 2)
    assert [p["nombre"] for p in ultima["items"]] == ["Camisetas"]
    assert vacia["items"] == [] and vacia["total"] == 5


@pytest.mark.parametrize(
    "consulta",
    [
        "pagina=0",
        "tamano=0",
        "tamano=101",
        "pagina=x",
        "activa=quizas",
        "vigente=2",
        "pagina=1000001",
    ],
)
def test_filtros_invalidos_dan_422(api, admin, consulta):
    assert api.get(f"{RUTA}?{consulta}", headers=admin).status_code == 422


def test_la_vigencia_del_listado_sigue_al_reloj_con_los_extremos_inclusivos(
    api, admin, crear_promocion, reloj
):
    crear_promocion("Navidad", "10", inicio="2026-12-20", fin="2026-12-31")
    instantes = [
        (datetime(2026, 12, 20, 4, 59, 59, tzinfo=UTC), False),  # 19/12 23:59:59 en Panamá
        (datetime(2026, 12, 20, 5, 0, 0, tzinfo=UTC), True),  # 20/12 00:00:00
        (datetime(2027, 1, 1, 4, 59, 59, tzinfo=UTC), True),  # 31/12 23:59:59
        (datetime(2027, 1, 1, 5, 0, 0, tzinfo=UTC), False),  # 01/01 00:00:00
    ]

    for instante, esperado in instantes:
        reloj(instante)
        assert [p["vigente"] for p in api.get(RUTA, headers=admin).json()["items"]] == [esperado]
        assert (len(api.get(f"{RUTA}/vigentes", headers=admin).json()) == 1) is esperado
        assert (api.get(f"{RUTA}?vigente=true", headers=admin).json()["total"] == 1) is esperado
        assert (api.get(f"{RUTA}?vigente=false", headers=admin).json()["total"] == 0) is esperado


# ---------- Elegir la mejor promoción (RN-18), sin base de datos ----------


def promo(id, pct, categoria_id=None):
    return Promocion(
        id=id,
        nombre=f"P{id}",
        descuento_pct=D(pct),
        categoria_id=categoria_id,
        activa=True,
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2026, 12, 31),
    )


def test_la_mejor_promocion_es_la_de_mayor_porcentaje():
    vigentes = [promo(1, "10", 7), promo(2, "15"), promo(3, "12.50", 7)]

    assert promociones.mejor_promocion(vigentes, 7).id == 2


def test_en_un_empate_gana_la_de_menor_id_sin_importar_el_orden_ni_la_categoria():
    for vigentes in (
        [promo(5, "10", 7), promo(2, "10"), promo(9, "10", 7)],
        [promo(9, "10", 7), promo(5, "10", 7), promo(2, "10")],
    ):
        assert promociones.mejor_promocion(vigentes, 7).id == 2


def test_solo_cuentan_las_de_la_categoria_del_producto_o_las_de_temporada():
    vigentes = [promo(1, "50", 8), promo(2, "5", 7)]

    assert promociones.mejor_promocion(vigentes, 7).id == 2
    assert promociones.mejor_promocion(vigentes, 9) is None
    assert promociones.mejor_promocion([], 7) is None
    assert buscar_promocion([], 7) is None


def test_buscar_promocion_devuelve_el_id_nombre_y_porcentaje():
    aplicada = buscar_promocion([promo(3, "12.50")], 7)

    assert (aplicada.id, aplicada.nombre, aplicada.descuento_pct) == (3, "P3", D("12.50"))


# ---------- La venta aplica sola la promoción (CA-M5-01 a CA-M5-05, RN-17 a RN-19) ----------


def test_ca_m5_01_el_piso_de_costo_limita_el_descuento_y_la_base_lo_exige(
    api, admin, motor, crear_producto, crear_variante, crear_promocion
):
    # Ejemplo C: precio 25.00, costo 18.00, 2 unidades, promoción del 40 %.
    producto = crear_producto("Polo", costo="18.00", venta="25.00")
    crear_variante(producto["id"], sku="POLO", stock_inicial=4)
    crear_promocion("Liquidación 40", "40")

    previa = calcular(api, admin, [art(1, 2)])
    respuesta = vender(api, admin, [art(1, 2)])

    for r in (previa, respuesta):
        linea = camiseta(r)
        assert (linea["descuento_monto"], linea["importe_neto"]) == ("14.00", "36.00")
        assert linea["descuento_limitado"] is True
        assert linea["descuento_pct"] == "40.00"  # el porcentaje de la promoción no se toca
        assert linea["promocion"]["nombre"] == "Liquidación 40"
    assert (respuesta.json()["itbms"], respuesta.json()["total"]) == ("2.52", "38.52")
    # La base rechaza cualquier descuento mayor (importe_neto por debajo del costo 36.00).
    for descuento in ("14.01", "20", "50"):
        with pytest.raises(IntegrityError) as error, motor.begin() as conexion:
            conexion.execute(
                text(
                    "INSERT INTO detalle_venta (venta_id, variante_id, cantidad, precio_unitario, "
                    "costo_unitario, promocion_id, promocion_nombre, descuento_pct, "
                    "descuento_monto, importe_bruto, importe_neto) VALUES "
                    "(1, 1, 2, 25, 18, 1, 'Liquidación 40', 40, :d, 50, 50 - :d)"
                ),
                {"d": D(descuento)},
            )
        assert error.value.orig.diag.constraint_name == "ck_detalle_venta_piso_de_costo"


@pytest.mark.parametrize("pct", ["1", "25", "50", "99.99", "100"])
@pytest.mark.parametrize(
    ("costo", "venta", "cantidad"),
    [("9.00", "20.00", 3), ("19.99", "20.00", 1), ("20.00", "20.00", 2)],
)
def test_ca_m5_01_el_precio_antes_de_itbms_nunca_queda_por_debajo_del_costo(
    api, admin, crear_producto, crear_variante, crear_promocion, pct, costo, venta, cantidad
):
    producto = crear_producto("Prenda", costo=costo, venta=venta)
    crear_variante(producto["id"], sku="P-1", stock_inicial=10)
    crear_promocion("Rebaja", pct)

    resultado = vender(api, admin, [art(1, cantidad)])

    assert resultado.status_code == 201, resultado.text
    cuerpo = resultado.json()
    linea = cuerpo["articulos"][0]
    assert D(linea["importe_neto"]) >= D(costo) * cantidad
    assert D(cuerpo["base_imponible"]) >= D(costo) * cantidad
    bruto = D(venta) * cantidad
    calculado = (bruto * D(pct) / 100).quantize(D("0.01"), rounding="ROUND_HALF_UP")
    assert linea["descuento_limitado"] is (calculado > bruto - D(costo) * cantidad)


def test_con_costo_igual_al_precio_la_promocion_se_aplica_con_descuento_cero(
    api, admin, motor, crear_producto, crear_variante, crear_promocion
):
    producto = crear_producto("Al costo", costo="20.00", venta="20.00")
    crear_variante(producto["id"], sku="AC-1", stock_inicial=2)
    crear_promocion("Rebaja", "30")

    linea = camiseta(vender(api, admin, [art(1)]))

    assert (linea["descuento_monto"], linea["importe_neto"]) == ("0.00", "20.00")
    assert linea["descuento_limitado"] is True
    assert linea["promocion"]["id"] == 1


@pytest.mark.parametrize(
    ("instante", "se_aplica"),
    [
        (datetime(2026, 12, 19, 17, 0, tzinfo=UTC), False),  # 19/12
        (datetime(2026, 12, 20, 4, 59, 59, tzinfo=UTC), False),  # 19/12 23:59:59 en Panamá
        (datetime(2026, 12, 20, 5, 0, 0, tzinfo=UTC), True),  # 20/12 00:00:00 en Panamá
        (datetime(2026, 12, 20, 17, 0, tzinfo=UTC), True),  # 20/12
        (datetime(2026, 12, 31, 17, 0, tzinfo=UTC), True),  # 31/12
        (datetime(2027, 1, 1, 4, 59, 59, tzinfo=UTC), True),  # 31/12 23:59:59 en Panamá
        (datetime(2027, 1, 1, 5, 0, 0, tzinfo=UTC), False),  # 01/01 00:00:00 en Panamá
        (datetime(2027, 1, 1, 17, 0, tzinfo=UTC), False),  # 01/01/2027
    ],
)
def test_ca_m5_02_la_promocion_se_aplica_solo_del_20_al_31_de_diciembre_inclusive(
    api, admin, tienda, crear_promocion, reloj, instante, se_aplica
):
    crear_promocion("Navidad", "10", inicio="2026-12-20", fin="2026-12-31")
    reloj(instante)

    previa = calcular(api, admin, [art(1)])
    real = vender(api, admin, [art(1)])

    for r in (previa, real):
        linea = camiseta(r)
        if se_aplica:
            assert linea["promocion"]["nombre"] == "Navidad"
            assert (linea["descuento_monto"], linea["importe_neto"]) == ("2.00", "18.00")
        else:
            assert linea["promocion"] is None
            assert (linea["descuento_monto"], linea["importe_neto"]) == ("0.00", "20.00")


def test_ca_m5_02_las_cuatro_fechas_del_criterio(api, admin, tienda, crear_promocion, reloj):
    crear_promocion("Navidad", "10", inicio="2026-12-20", fin="2026-12-31")
    aplicada = {}

    for dia in ("2026-12-19", "2026-12-20", "2026-12-31", "2027-01-01"):
        reloj(dia)
        aplicada[dia] = camiseta(vender(api, admin, [art(1)]))["promocion"] is not None

    assert aplicada == {
        "2026-12-19": False,
        "2026-12-20": True,
        "2026-12-31": True,
        "2027-01-01": False,
    }


def test_una_promocion_fuera_de_fecha_no_gana_a_una_vigente_menor(
    api, admin, tienda, crear_promocion
):
    crear_promocion("Vencida", "50", inicio="2026-11-01", fin="2026-12-13")
    crear_promocion("Futura", "40", inicio="2026-12-15", fin="2026-12-31")
    crear_promocion("Vigente", "5")

    linea = camiseta(vender(api, admin, [art(1)]))

    assert linea["promocion"]["nombre"] == "Vigente"
    assert linea["descuento_monto"] == "1.00"


def test_ca_m5_03_la_de_categoria_y_la_de_temporada_cada_una_en_su_articulo_sin_acumular(
    api, admin, motor, tienda, crear_promocion
):
    crear_promocion("Camisetas", "10", categoria_id=cat(tienda))
    crear_promocion("Temporada", "5")

    previa = calcular(api, admin, [art(1), art(2)])
    respuesta = vender(api, admin, [art(1), art(2)])

    for r in (previa, respuesta):
        camisa, jean = r.json()["articulos"]
        assert camisa["promocion"]["nombre"] == "Camisetas"
        assert (camisa["descuento_pct"], camisa["descuento_monto"], camisa["importe_neto"]) == (
            "10.00",
            "2.00",
            "18.00",
        )
        assert jean["promocion"]["nombre"] == "Temporada"
        # 45.50 x 5 % = 2.275, que se redondea half up a 2.28
        assert (jean["descuento_pct"], jean["descuento_monto"], jean["importe_neto"]) == (
            "5.00",
            "2.28",
            "43.22",
        )
        assert r.json()["descuento_total"] == "4.28"  # 2.00 + 2.28: ninguna acumula
    with motor.connect() as conexion:
        filas = conexion.execute(
            text("SELECT promocion_id, promocion_nombre FROM detalle_venta ORDER BY id")
        ).all()
    assert [tuple(f) for f in filas] == [(1, "Camisetas"), (2, "Temporada")]


@pytest.mark.parametrize("orden", [("10", "15"), ("15", "10")])
def test_ca_m5_04_con_dos_promociones_aplicables_se_usa_solo_la_de_15(
    api, admin, tienda, crear_promocion, orden
):
    for pct in orden:
        crear_promocion(f"Promo {pct}", pct, categoria_id=cat(tienda))

    previa = camiseta(calcular(api, admin, [art(1, 2)]))
    real = camiseta(vender(api, admin, [art(1, 2)]))

    for linea in (previa, real):
        assert linea["promocion"]["nombre"] == "Promo 15"
        assert (linea["descuento_pct"], linea["descuento_monto"]) == ("15.00", "6.00")
        assert linea["importe_neto"] == "34.00"  # 40.00 - 6.00; no 40.00 - 10 % - 15 %


def test_ca_m5_04_la_de_categoria_y_la_de_temporada_compiten_por_porcentaje(
    api, admin, tienda, crear_promocion
):
    crear_promocion("Camisetas 10", "10", categoria_id=cat(tienda))
    crear_promocion("Temporada 15", "15")

    assert camiseta(vender(api, admin, [art(1)]))["promocion"]["nombre"] == "Temporada 15"


def test_un_empate_de_porcentaje_lo_gana_la_de_menor_id_en_calcular_y_en_vender(
    api, admin, tienda, crear_promocion
):
    # El id 1 es la de temporada y el 2 la de categoría: la especificidad no cuenta, el id sí.
    crear_promocion("Zeta temporada", "10")
    crear_promocion("Alfa categoría", "10", categoria_id=cat(tienda))

    for r in (calcular(api, admin, [art(1)]), vender(api, admin, [art(1)])):
        assert camiseta(r)["promocion"] == {
            "id": 1,
            "nombre": "Zeta temporada",
            "descuento_pct": "10.00",
        }


def test_el_empate_lo_decide_el_id_aunque_se_edite_la_otra(api, admin, tienda, crear_promocion):
    crear_promocion("Primera", "5")
    segunda = crear_promocion("Segunda", "5")
    api.patch(f"{RUTA}/{segunda['id']}", json={"descuento_pct": "10"}, headers=admin)
    api.patch(f"{RUTA}/{segunda['id']}", json={"descuento_pct": "5"}, headers=admin)

    assert camiseta(vender(api, admin, [art(1)]))["promocion"]["nombre"] == "Primera"


def test_ca_m5_05_una_promocion_desactivada_no_se_aplica(api, admin, tienda, crear_promocion):
    promocion = crear_promocion("Apagada", "30", categoria_id=cat(tienda))
    api.patch(f"{RUTA}/{promocion['id']}", json={"activa": False}, headers=admin)

    previa = camiseta(calcular(api, admin, [art(1)]))
    real = camiseta(vender(api, admin, [art(1)]))

    for linea in (previa, real):
        assert linea["promocion"] is None
        assert (linea["descuento_pct"], linea["descuento_monto"]) == ("0.00", "0.00")
    api.patch(f"{RUTA}/{promocion['id']}", json={"activa": True}, headers=admin)
    assert camiseta(vender(api, admin, [art(1)]))["promocion"]["id"] == promocion["id"]


def test_una_promocion_de_otra_categoria_no_se_aplica(api, admin, tienda, crear_promocion):
    crear_promocion("Solo jeans", "50", categoria_id=cat(tienda, "jean"))

    camisa, jean = vender(api, admin, [art(1), art(2)]).json()["articulos"]

    assert camisa["promocion"] is None
    assert jean["promocion"]["nombre"] == "Solo jeans"


def test_cambiar_la_categoria_de_la_promocion_cambia_a_quien_se_le_aplica(
    api, admin, tienda, crear_promocion
):
    promocion = crear_promocion("Cambiante", "20", categoria_id=cat(tienda))
    api.patch(
        f"{RUTA}/{promocion['id']}", json={"categoria_id": cat(tienda, "jean")}, headers=admin
    )

    camisa, jean = vender(api, admin, [art(1), art(2)]).json()["articulos"]

    assert (camisa["promocion"], jean["promocion"]["id"]) == (None, promocion["id"])


def test_la_promocion_del_100_por_ciento_deja_el_precio_en_el_costo(
    api, admin, tienda, crear_promocion
):
    crear_promocion("Regalo", "100")

    camisa, jean = vender(api, admin, [art(1, 2), art(2)]).json()["articulos"]

    assert (camisa["descuento_monto"], camisa["importe_neto"]) == ("22.00", "18.00")  # costo 9 x 2
    assert (jean["descuento_monto"], jean["importe_neto"]) == ("23.50", "22.00")
    assert camisa["descuento_limitado"] is True and jean["descuento_limitado"] is True


def test_el_vendedor_tambien_recibe_las_promociones_automaticas(
    api, vendedor, tienda, crear_promocion
):
    crear_promocion("Camisetas", "10", categoria_id=cat(tienda))

    r = vender(api, vendedor, [art(1)])

    assert r.status_code == 201
    assert camiseta(r)["descuento_monto"] == "2.00"
    sin_costos(r.text)


def test_ca_m5_08_el_vendedor_no_ve_descuento_limitado_ni_costo_y_el_admin_si(
    api, admin, vendedor, crear_producto, crear_variante, crear_promocion
):
    producto = crear_producto("Polo", costo="18.00", venta="25.00")
    crear_variante(producto["id"], sku="POLO", stock_inicial=6)
    crear_promocion("Liquidación", "40")

    de_admin = vender(api, admin, [art(1, 2)])
    de_vendedor = vender(api, vendedor, [art(1, 2)])
    previa_vendedor = calcular(api, vendedor, [art(1, 2)])
    previa_admin = calcular(api, admin, [art(1, 2)])

    for r in (de_admin, previa_admin):
        assert camiseta(r)["descuento_limitado"] is True
        assert camiseta(r)["costo_unitario"] == "18.00"
    assert (
        api.get(f"/api/ventas/{de_admin.json()['id']}", headers=admin).json()["articulos"][0][
            "descuento_limitado"
        ]
        is True
    )
    for respuesta in (
        de_vendedor,
        previa_vendedor,
        api.get(f"/api/ventas/{de_vendedor.json()['id']}", headers=vendedor),
        api.get(f"/api/ventas/{de_admin.json()['id']}", headers=vendedor),
        api.get("/api/ventas", headers=vendedor),
    ):
        assert respuesta.status_code in (200, 201)
        sin_costos(respuesta.text)
    # Limitación conocida de RN-09: el neto del vendedor sigue siendo costo x cantidad.
    assert camiseta(de_vendedor)["importe_neto"] == "36.00"


# ---------- RN-13: editar la promoción no altera las ventas pasadas ----------


def test_editar_renombrar_desactivar_o_mover_fechas_no_altera_una_venta_hecha(
    api, admin, vendedor, motor, tienda, crear_promocion
):
    promocion = crear_promocion("Camisetas 10 %", "10", categoria_id=cat(tienda))
    hecha = vender(api, vendedor, [art(1, 2), art(2)]).json()
    original = api.get(f"/api/ventas/{hecha['id']}", headers=admin).json()
    assert original["articulos"][0]["promocion"] == {
        "id": promocion["id"],
        "nombre": "Camisetas 10 %",
        "descuento_pct": "10.00",
    }

    for cambio in (
        {"nombre": "Camisetas 25 %", "descuento_pct": "25"},
        {"activa": False},
        {"fecha_inicio": "2030-01-01", "fecha_fin": "2030-01-02"},
        {"categoria_id": None},
    ):
        assert api.patch(f"{RUTA}/{promocion['id']}", json=cambio, headers=admin).status_code == 200
        for cabecera in (admin, vendedor):
            despues = api.get(f"/api/ventas/{hecha['id']}", headers=cabecera).json()
            if cabecera is vendedor:
                assert despues["articulos"][0]["promocion"] == original["articulos"][0]["promocion"]
            else:
                assert despues == original
    with motor.connect() as conexion:
        fila = conexion.execute(
            text(
                "SELECT promocion_id, promocion_nombre, descuento_pct "
                "FROM detalle_venta ORDER BY id"
            )
        ).first()
    assert tuple(fila) == (promocion["id"], "Camisetas 10 %", D("10.00"))
    # Y la venta que sigue sí usa lo nuevo (la promoción quedó de temporada, activa y futura).
    assert camiseta(vender(api, admin, [art(1)]))["promocion"] is None


def test_una_venta_vieja_conserva_el_nombre_aunque_se_renombre_y_la_nueva_usa_el_nuevo(
    api, admin, tienda, crear_promocion
):
    promocion = crear_promocion("Camisetas", "10", categoria_id=cat(tienda))
    vieja = vender(api, admin, [art(1)]).json()
    api.patch(
        f"{RUTA}/{promocion['id']}",
        json={"nombre": "Camisetas, ahora 20 %", "descuento_pct": "20"},
        headers=admin,
    )

    nueva = vender(api, admin, [art(1)]).json()

    assert vieja["articulos"][0]["promocion"]["nombre"] == "Camisetas"
    assert vieja["articulos"][0]["descuento_pct"] == "10.00"
    assert nueva["articulos"][0]["promocion"] == {
        "id": promocion["id"],
        "nombre": "Camisetas, ahora 20 %",
        "descuento_pct": "20.00",
    }


def test_la_base_no_deja_borrar_una_promocion_usada_ni_una_categoria_con_promocion(
    api, admin, motor, tienda, crear_promocion
):
    promocion = crear_promocion("Camisetas", "10", categoria_id=cat(tienda))
    vender(api, admin, [art(1)])

    with pytest.raises(IntegrityError) as error, motor.begin() as conexion:
        conexion.execute(text("DELETE FROM promociones WHERE id = :id"), {"id": promocion["id"]})
    assert error.value.orig.diag.constraint_name == "fk_detalle_venta_promocion_id_promociones"
    with pytest.raises(IntegrityError) as error, motor.begin() as conexion:
        conexion.execute(text("DELETE FROM categorias WHERE id = :id"), {"id": cat(tienda)})
    assert error.value.orig.diag.constraint_name in (
        "fk_promociones_categoria_id_categorias",
        "fk_productos_categoria_id_categorias",
    )


# ---------- La base (RN-17) ----------


@pytest.mark.parametrize(
    ("columnas", "restriccion"),
    [
        ("descuento_pct = 0", "ck_promociones_descuento_pct_en_rango"),
        ("descuento_pct = -5", "ck_promociones_descuento_pct_en_rango"),
        ("descuento_pct = 100.01", "ck_promociones_descuento_pct_en_rango"),
        ("fecha_fin = fecha_inicio - 1", "ck_promociones_fechas_en_orden"),
        ("categoria_id = 999", "fk_promociones_categoria_id_categorias"),
        ("creado_por = 999", "fk_promociones_creado_por_usuarios"),
        ("nombre = NULL", None),
    ],
)
def test_la_base_rechaza_promociones_invalidas(
    api, admin, motor, crear_promocion, columnas, restriccion
):
    crear_promocion()

    with pytest.raises(IntegrityError) as error, motor.begin() as conexion:
        conexion.execute(text(f"UPDATE promociones SET {columnas} WHERE id = 1"))

    if restriccion:
        assert error.value.orig.diag.constraint_name == restriccion


def test_la_base_acepta_el_100_y_un_dia_y_pone_activa_por_defecto(
    api, admin, motor, crear_promocion
):
    crear_promocion()
    with motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO promociones (nombre, descuento_pct, fecha_inicio, fecha_fin, "
                "creado_por) VALUES ('Un día', 100, '2026-12-14', '2026-12-14', 1)"
            )
        )
        activa = conexion.scalar(text("SELECT activa FROM promociones WHERE nombre = 'Un día'"))
    assert activa is True


# ---------- Una sola lectura de "hoy" y de promociones por venta ----------


def contar_consultas(motor, accion, fragmento):
    """Cuántas sentencias que contienen `fragmento` corre `accion()`."""
    vistas = []

    def registrar(conexion, cursor, sentencia, *resto):
        if threading.current_thread().name.startswith("alertas-n8n"):
            return  # el hilo del webhook (RN-23) corre aparte de la solicitud: no cuenta
        if fragmento in sentencia:
            vistas.append(sentencia)

    event.listen(motor, "before_cursor_execute", registrar)
    try:
        accion()
    finally:
        event.remove(motor, "before_cursor_execute", registrar)
    return len(vistas)


def test_las_promociones_se_cargan_una_sola_vez_por_venta_sin_importar_los_articulos(
    api, admin, motor, crear_producto, crear_variante, crear_promocion
):
    producto = crear_producto()
    for n in range(8):
        crear_variante(producto["id"], sku=f"M-{n}", talla=str(n), stock_inicial=5)
    crear_promocion("Jeans", "10")
    crear_promocion("Otra", "20")

    cargas = [
        contar_consultas(motor, lambda a=a, f=f: f(api, admin, a), "FROM promociones")
        for f in (calcular, vender)
        for a in ([art(1)], [art(n) for n in range(1, 9)])
    ]

    assert cargas == [1, 1, 1, 1]


def test_hoy_se_lee_una_sola_vez_por_venta_y_por_calculo(
    api, admin, monkeypatch, crear_producto, crear_variante, crear_promocion
):
    producto = crear_producto()
    for n in range(5):
        crear_variante(producto["id"], sku=f"M-{n}", talla=str(n), stock_inicial=5)
    crear_promocion()
    lecturas = []
    original = reloj_app.ahora

    def contada():
        lecturas.append(1)
        return original()

    monkeypatch.setattr(reloj_app, "ahora", contada)

    assert vender(api, admin, [art(n) for n in range(1, 6)]).status_code == 201
    una_venta = len(lecturas)
    assert calcular(api, admin, [art(1), art(2), art(3)]).status_code == 200
    con_calculo = len(lecturas)

    assert una_venta == 1
    assert con_calculo - una_venta == 1


def test_toda_la_venta_usa_el_mismo_dia_aunque_el_reloj_cruce_la_medianoche(
    api, admin, monkeypatch, crear_producto, crear_variante, crear_promocion
):
    # Si "hoy" se leyera por artículo, el segundo vería el 21/12 y no la promoción del 20/12.
    producto = crear_producto()
    for n in range(2):
        crear_variante(producto["id"], sku=f"M-{n}", talla=str(n), stock_inicial=5)
    crear_promocion("Un día", "10", inicio="2026-12-20", fin="2026-12-20")
    instantes = iter(
        [datetime(2026, 12, 21, 4, 59, 59, tzinfo=UTC)]
        + [datetime(2026, 12, 21, 5, 0, 1, tzinfo=UTC)] * 10
    )
    monkeypatch.setattr(reloj_app, "ahora", lambda: next(instantes))

    articulos = vender(api, admin, [art(1), art(2)]).json()["articulos"]

    assert [a["promocion"] is not None for a in articulos] == [True, True]


def test_una_venta_que_falla_por_stock_no_deja_nada_aunque_haya_promocion(
    api, admin, motor, tienda, crear_promocion
):
    crear_promocion("Camisetas", "10", categoria_id=cat(tienda))

    respuesta = vender(api, admin, [art(1, 2), art(2, 99)])

    assert respuesta.status_code == 409
    assert stocks(motor) == {1: 5, 2: 3}
    with motor.connect() as conexion:
        assert conexion.scalar(text("SELECT count(*) FROM detalle_venta")) == 0
