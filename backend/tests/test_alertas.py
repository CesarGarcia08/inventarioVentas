"""Alertas de stock bajo (issue #11): CA-M7-01 a CA-M7-04, CA-M7-07 y CA-M7-11, RN-23."""

import re
import threading
import time

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Variante
from app.services import alertas
from tests.conftest import verificar_stock_igual_a_movimientos

RUTA = "/api/alertas-stock"
FECHA = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?-05:00"
JEAN = 2  # `tienda`: variante 2, Jean slim 32 negro, stock 3
CAMISETA = 1  # `tienda`: variante 1, Camiseta M azul, stock 5


def vender(api, cabecera, variante_id, cantidad=1):
    articulos = [{"variante_id": variante_id, "cantidad": cantidad}]
    return api.post("/api/ventas", json={"articulos": articulos}, headers=cabecera)


def comprar(api, admin, variante_id, cantidad):
    proveedor = api.post("/api/proveedores", json={"nombre": "Textiles"}, headers=admin)
    proveedor_id = proveedor.json()["id"] if proveedor.status_code == 201 else 1
    cuerpo = {
        "proveedor_id": proveedor_id,
        "articulos": [{"variante_id": variante_id, "cantidad": cantidad, "costo_unitario": "9.00"}],
    }
    respuesta = api.post("/api/compras", json=cuerpo, headers=admin)
    assert respuesta.status_code == 201, respuesta.text


def poner_minimo(api, admin, variante_id, minimo):
    respuesta = api.patch(
        f"/api/variantes/{variante_id}", json={"stock_minimo": minimo}, headers=admin
    )
    assert respuesta.status_code == 200, respuesta.text


def listar(api, admin, **params):
    alertas.esperar_envios()
    respuesta = api.get(RUTA, params=params, headers=admin)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def filas(motor):
    with motor.connect() as conexion:
        return conexion.execute(text("SELECT * FROM alertas_stock ORDER BY id")).mappings().all()


@pytest.fixture
def jean_min2(api, admin, tienda):
    """Jean con stock 3 y mínimo 2: todavía no está en el mínimo, así que no hay alerta."""
    poner_minimo(api, admin, JEAN, 2)
    assert listar(api, admin, estado="todas")["total"] == 0


# ---------- CA-M7-01: llegar al mínimo emite la alerta y el webhook ----------


def test_ca_m7_01_llegar_al_minimo_crea_una_alerta_y_envia_el_webhook(
    api, admin, vendedor, jean_min2, n8n, motor
):
    assert vender(api, vendedor, JEAN).status_code == 201  # 3 -> 2 = mínimo
    alertas.esperar_envios()

    assert len(n8n.cargas) == 1
    carga = n8n.cargas[0]
    assert carga == {
        "alerta_id": 1,
        "variante_id": JEAN,
        "sku": "JEAN-32-NEG",
        "producto": "Jean slim",
        "talla": "32",
        "color": "negro",
        "stock": 2,
        "stock_minimo": 2,
        "emitida_en": carga["emitida_en"],
    }
    assert re.fullmatch(FECHA, carga["emitida_en"])

    datos = listar(api, admin)
    assert datos["total"] == 1 and (datos["pagina"], datos["tamano"]) == (1, 20)
    alerta = datos["items"][0]
    assert alerta == {
        "id": 1,
        "variante_id": JEAN,
        "sku": "JEAN-32-NEG",
        "producto": "Jean slim",
        "talla": "32",
        "color": "negro",
        "stock_al_emitir": 2,
        "stock_minimo": 2,
        "emitida_en": alerta["emitida_en"],
        "estado_envio": "enviada",
        "error_envio": None,
        "repuesta_en": None,
    }
    assert filas(motor)[0]["enviada_en"] is not None


def test_una_venta_por_encima_del_minimo_no_emite_nada(api, admin, vendedor, jean_min2, n8n):
    assert vender(api, vendedor, CAMISETA).status_code == 201  # camiseta 5 -> 4, mínimo 0
    alertas.esperar_envios()
    assert n8n.cargas == []
    assert listar(api, admin, estado="todas")["total"] == 0


def test_con_minimo_cero_la_alerta_sale_al_agotarse(api, admin, vendedor, tienda, n8n):
    assert vender(api, vendedor, JEAN, 2).status_code == 201  # 3 -> 1: aún sobre el mínimo 0
    assert listar(api, admin)["total"] == 0
    assert vender(api, vendedor, JEAN, 1).status_code == 201  # 0 <= 0
    datos = listar(api, admin)
    assert [(a["stock_al_emitir"], a["stock_minimo"]) for a in datos["items"]] == [(0, 0)]
    assert len(n8n.cargas) == 1


# ---------- CA-M7-02: no se repite mientras siga abierta ----------


def test_ca_m7_02_otra_venta_con_la_alerta_abierta_no_crea_otra_ni_otro_webhook(
    api, admin, vendedor, jean_min2, n8n
):
    vender(api, vendedor, JEAN)  # 2: alerta
    vender(api, vendedor, JEAN)  # 1: la alerta sigue abierta
    alertas.esperar_envios()

    assert len(n8n.cargas) == 1
    assert listar(api, admin, estado="todas")["total"] == 1


# ---------- CA-M7-03: reponer cierra la alerta y una nueva bajada emite otra ----------


def test_ca_m7_03_reponer_cierra_la_alerta_y_otra_bajada_emite_una_nueva(
    api, admin, vendedor, jean_min2, n8n
):
    vender(api, vendedor, JEAN)  # 2: alerta 1
    comprar(api, admin, JEAN, 5)  # 7 > 2: se cierra
    cerrada = listar(api, admin, estado="todas")["items"]
    assert [(a["id"], a["repuesta_en"] is not None) for a in cerrada] == [(1, True)]
    assert re.fullmatch(FECHA, cerrada[0]["repuesta_en"])
    assert listar(api, admin)["total"] == 0  # `abiertas` ya no la muestra

    assert vender(api, vendedor, JEAN, 5).status_code == 201  # 2: alerta 2
    alertas.esperar_envios()

    assert [c["alerta_id"] for c in n8n.cargas] == [1, 2]
    todas = listar(api, admin, estado="todas")["items"]
    assert [a["id"] for a in todas] == [2, 1]  # la más reciente primero
    assert [a["id"] for a in listar(api, admin)["items"]] == [2]


def test_cada_ciclo_de_bajar_y_reponer_deja_su_propia_alerta(api, admin, vendedor, jean_min2, n8n):
    vender(api, vendedor, JEAN)  # 2: alerta 1
    comprar(api, admin, JEAN, 1)  # 3 > 2: se cierra
    assert listar(api, admin)["total"] == 0
    vender(api, vendedor, JEAN)  # 2: alerta 2
    comprar(api, admin, JEAN, 1)  # 3: se cierra
    assert [a["id"] for a in listar(api, admin, estado="todas")["items"]] == [2, 1]


# ---------- CA-M7-04: n8n apagado ----------


def test_ca_m7_04_con_n8n_apagado_la_venta_se_completa_y_la_alerta_queda_fallida(
    api, admin, vendedor, jean_min2, n8n, motor
):
    n8n.apagado = True

    respuesta = vender(api, vendedor, JEAN)

    assert respuesta.status_code == 201
    alerta = listar(api, admin)["items"][0]
    assert alerta["estado_envio"] == "fallida"
    assert alerta["error_envio"] == "no se pudo conectar con n8n"
    assert filas(motor)[0]["enviada_en"] is None
    verificar_stock_igual_a_movimientos(motor)


def test_sin_url_configurada_la_alerta_queda_fallida_con_un_motivo_claro(
    api, admin, vendedor, jean_min2, n8n, monkeypatch
):
    monkeypatch.setattr(alertas, "configuracion", lambda: alertas.ConfigWebhook(None, None, 1.0))

    assert vender(api, vendedor, JEAN).status_code == 201

    alerta = listar(api, admin)["items"][0]
    assert alerta["estado_envio"] == "fallida"
    assert alerta["error_envio"] == "N8N_WEBHOOK_URL no está configurada"
    assert n8n.cargas == []


def test_un_error_inesperado_al_enviar_deja_la_alerta_fallida_y_no_pendiente(
    api, admin, vendedor, jean_min2, monkeypatch
):
    def explota(*args):
        raise RuntimeError("detalle interno con http://secreto.local/x")

    monkeypatch.setattr(alertas, "publicar", explota)
    assert vender(api, vendedor, JEAN).status_code == 201

    alerta = listar(api, admin)["items"][0]
    assert alerta["estado_envio"] == "fallida"
    assert "secreto" not in alerta["error_envio"] and "http" not in alerta["error_envio"]


def test_la_solicitud_no_espera_a_n8n_y_mientras_tanto_la_alerta_esta_pendiente_y_visible(
    api, admin, vendedor, jean_min2, n8n
):
    n8n.espera = threading.Event()  # n8n "tarda": el envío queda detenido

    inicio = time.monotonic()
    respuesta = vender(api, vendedor, JEAN)
    duracion = time.monotonic() - inicio

    assert respuesta.status_code == 201
    assert duracion < 5  # el envío está detenido hasta 10 s: la venta no lo esperó
    pendiente = api.get(RUTA, headers=admin).json()["items"]  # sin esperar el envío
    assert [a["estado_envio"] for a in pendiente] == ["pendiente"]

    n8n.espera.set()
    assert [a["estado_envio"] for a in listar(api, admin)["items"]] == ["enviada"]


# ---------- Un rollback nunca envía ----------


def test_una_venta_rechazada_no_deja_alerta_ni_webhook(api, admin, vendedor, jean_min2, n8n, motor):
    # El jean llegaría al mínimo, pero la camiseta no alcanza: 409 y se deshace todo.
    articulos = [{"variante_id": JEAN, "cantidad": 1}, {"variante_id": CAMISETA, "cantidad": 99}]
    respuesta = api.post("/api/ventas", json={"articulos": articulos}, headers=vendedor)

    assert respuesta.status_code == 409
    alertas.esperar_envios()
    assert n8n.cargas == []
    assert filas(motor) == []


def test_un_rollback_despues_de_evaluar_descarta_los_envios_pendientes(motor, tienda, n8n, admin):
    with Session(motor) as sesion:
        sesion.execute(text("UPDATE variantes SET stock_minimo = 3 WHERE id = 2"))
        alertas.evaluar(sesion, [sesion.get(Variante, JEAN)])
        assert sesion.info["alertas_pendientes"]
        sesion.rollback()
        assert "alertas_pendientes" not in sesion.info
    alertas.esperar_envios()
    assert n8n.cargas == [] and filas(motor) == []


# ---------- Todas las operaciones que cambian el stock ----------


def test_un_ajuste_por_dano_que_llega_al_minimo_emite_la_alerta(api, admin, jean_min2, n8n):
    cuerpo = {"variante_id": JEAN, "tipo": "dano", "cantidad": 1, "motivo": "Rota"}
    assert api.post("/api/inventario/ajustes", json=cuerpo, headers=admin).status_code == 201
    assert [a["stock_al_emitir"] for a in listar(api, admin)["items"]] == [2]


def test_un_conteo_fisico_por_debajo_del_minimo_emite_y_uno_por_encima_cierra(
    api, admin, jean_min2, n8n
):
    def contar(stock):
        cuerpo = {"variante_id": JEAN, "tipo": "conteo", "stock_contado": stock, "motivo": "Conteo"}
        assert api.post("/api/inventario/ajustes", json=cuerpo, headers=admin).status_code == 201

    contar(1)
    assert [a["stock_al_emitir"] for a in listar(api, admin)["items"]] == [1]
    contar(9)
    assert listar(api, admin)["total"] == 0
    assert listar(api, admin, estado="todas")["total"] == 1


def test_una_devolucion_que_sube_el_stock_sobre_el_minimo_cierra_la_alerta(
    api, admin, jean_min2, n8n
):
    venta = vender(api, admin, JEAN).json()  # 2: alerta
    detalle_id = venta["articulos"][0]["id"]
    cuerpo = {
        "venta_id": venta["id"],
        "motivo": "Talla equivocada",
        "prendas_en_buen_estado": True,
        "articulos": [{"detalle_venta_id": detalle_id, "cantidad": 1}],
    }
    assert api.post("/api/devoluciones", json=cuerpo, headers=admin).status_code == 201  # 3 > 2

    assert listar(api, admin)["total"] == 0
    assert listar(api, admin, estado="todas")["items"][0]["repuesta_en"] is not None


# ---------- CA-M7-11: cambiar `stock_minimo` ----------


def test_ca_m7_11_subir_el_minimo_emite_y_bajarlo_cierra(api, admin, tienda, n8n):
    poner_minimo(api, admin, CAMISETA, 3)  # stock 5 > 3: sin alerta
    assert listar(api, admin, estado="todas")["total"] == 0

    poner_minimo(api, admin, CAMISETA, 6)  # 5 <= 6
    assert [(a["stock_al_emitir"], a["stock_minimo"]) for a in listar(api, admin)["items"]] == [
        (5, 6)
    ]
    assert len(n8n.cargas) == 1

    poner_minimo(api, admin, CAMISETA, 2)  # 5 > 2: se cierra
    assert listar(api, admin)["total"] == 0
    assert listar(api, admin, estado="todas")["items"][0]["repuesta_en"] is not None


def test_cambiar_otro_campo_o_repetir_el_mismo_minimo_no_reevalua(api, admin, tienda, n8n):
    # El jean ya tiene stock 3 y mínimo 0. Un PATCH de otro campo no emite nada.
    api.patch(f"/api/variantes/{JEAN}", json={"color": "azul"}, headers=admin)
    poner_minimo(api, admin, JEAN, 0)  # mismo valor
    assert listar(api, admin, estado="todas")["total"] == 0


def test_bajar_el_minimo_con_una_alerta_abierta_pero_aun_en_el_minimo_la_mantiene(
    api, admin, tienda, n8n
):
    poner_minimo(api, admin, JEAN, 3)  # stock 3 <= 3: alerta
    poner_minimo(api, admin, JEAN, 4)  # sigue en el mínimo: no se repite
    assert listar(api, admin, estado="todas")["total"] == 1
    assert len(n8n.cargas) == 1


# ---------- Variante nueva ----------


def test_una_variante_creada_con_stock_inicial_en_el_minimo_emite_la_alerta(
    api, admin, crear_producto, crear_variante, n8n
):
    crear_variante(crear_producto()["id"], stock_inicial=2, stock_minimo=3)
    assert [(a["stock_al_emitir"], a["stock_minimo"]) for a in listar(api, admin)["items"]] == [
        (2, 3)
    ]


def test_una_variante_creada_sin_stock_no_emite_ni_con_minimo_cero_ni_con_minimo_mayor(
    api, admin, crear_producto, crear_variante, n8n
):
    producto = crear_producto()["id"]
    crear_variante(producto, sku="A-1", talla="S")  # stock 0, mínimo 0
    crear_variante(producto, sku="A-2", talla="M", stock_minimo=5)  # stock 0, mínimo 5
    assert listar(api, admin, estado="todas")["total"] == 0
    assert n8n.cargas == []


def test_el_stock_inicial_sobre_el_minimo_no_emite(api, admin, crear_producto, crear_variante):
    crear_variante(crear_producto()["id"], stock_inicial=10, stock_minimo=3)
    assert listar(api, admin, estado="todas")["total"] == 0


# ---------- La base es la garantía final ----------


def test_el_indice_unico_parcial_impide_dos_alertas_abiertas_de_una_variante(motor, tienda):
    insertar = text(
        "INSERT INTO alertas_stock (variante_id, stock_al_emitir, stock_minimo, repuesta_en) "
        "VALUES (2, 1, 3, :repuesta)"
    )
    with motor.begin() as conexion:
        conexion.execute(insertar, {"repuesta": None})
        conexion.execute(insertar, {"repuesta": "2026-12-14"})  # cerradas: todas las que se quiera
        conexion.execute(insertar, {"repuesta": "2026-12-15"})
    with pytest.raises(IntegrityError), motor.begin() as conexion:
        conexion.execute(insertar, {"repuesta": None})


def test_una_carrera_por_la_misma_alerta_no_tumba_la_operacion(motor, tienda, n8n):
    with Session(motor) as otra, Session(motor) as sesion:
        variante = sesion.get(Variante, JEAN)
        # Otra transacción ya abrió y confirmó la alerta antes de que esta la insertara.
        otra.execute(
            text(
                "INSERT INTO alertas_stock (variante_id, stock_al_emitir, stock_minimo) "
                "VALUES (2, 3, 3)"
            )
        )
        otra.commit()

        alertas._abrir(sesion, variante)  # choca con el índice único: se descarta sin error

        assert "alertas_pendientes" not in sesion.info
        sesion.execute(text("SELECT 1"))  # la sesión sigue utilizable
        sesion.commit()
    alertas.esperar_envios()
    assert n8n.cargas == [] and len(filas(motor)) == 1


def test_el_stock_final_con_varias_variantes_en_una_misma_venta(api, admin, jean_min2, n8n):
    poner_minimo(api, admin, CAMISETA, 4)
    cuerpo = {
        "articulos": [
            {"variante_id": JEAN, "cantidad": 1},
            {"variante_id": CAMISETA, "cantidad": 1},
        ]
    }
    assert api.post("/api/ventas", json=cuerpo, headers=admin).status_code == 201
    alertas.esperar_envios()
    assert sorted(c["sku"] for c in n8n.cargas) == ["CAM-M-AZU", "JEAN-32-NEG"]


# ---------- GET /api/alertas-stock ----------


def test_solo_el_administrador_ve_las_alertas(api, vendedor):
    assert api.get(RUTA).status_code == 401
    respuesta = api.get(RUTA, headers=vendedor)
    assert respuesta.status_code == 403
    assert respuesta.json()["error"]["codigo"] == "PERMISO_DENEGADO"


def test_estado_invalido_da_422_y_otros_metodos_405(api, admin):
    assert api.get(RUTA, params={"estado": "cerradas"}, headers=admin).status_code == 422
    assert api.get(RUTA, params={"pagina": 0}, headers=admin).status_code == 422
    assert api.post(RUTA, json={}, headers=admin).status_code == 405
    assert api.delete(RUTA, headers=admin).status_code == 405


def test_el_listado_pagina(api, admin, tienda, n8n):
    for variante in (JEAN, CAMISETA):
        poner_minimo(api, admin, variante, 9)  # ambas por debajo: dos alertas
    datos = listar(api, admin, tamano=1, pagina=2)
    assert (datos["total"], datos["pagina"], datos["tamano"], len(datos["items"])) == (2, 2, 1, 1)
    assert datos["items"][0]["id"] == 1


def test_las_pruebas_nunca_usan_el_envio_real(n8n):
    assert alertas.publicar == n8n.publicar
    assert alertas.configuracion().url.endswith(".invalid/webhook/x")


# ---------- Solo el commit de la transacción raíz publica (puntos de guardado) ----------


@pytest.fixture
def dos_bajo_minimo(motor, tienda):
    """Las dos variantes de `tienda` quedan con `stock <= mínimo`, pero sin alerta todavía."""
    with motor.begin() as conexion:
        conexion.execute(text("UPDATE variantes SET stock_minimo = 9"))


@pytest.fixture
def encolados(monkeypatch):
    """Cada llamada a `_encolar` (lo que saldría hacia n8n), sin enviar nada."""
    lista = []
    monkeypatch.setattr(alertas, "_encolar", lambda motor, ids: lista.append(list(ids)))
    return lista


def evaluar_las_dos(sesion):
    alertas.evaluar(sesion, [sesion.get(Variante, CAMISETA), sesion.get(Variante, JEAN)])


def test_dos_alertas_en_una_sesion_no_se_encolan_antes_del_commit_y_si_despues(
    motor, dos_bajo_minimo, encolados
):
    with Session(motor) as sesion:
        evaluar_las_dos(sesion)  # cada alerta abrió y liberó su propio punto de guardado
        assert encolados == []
        sesion.commit()
    assert encolados == [[1, 2]]


def test_un_rollback_no_encola_ninguna_de_las_dos_alertas(motor, dos_bajo_minimo, encolados):
    with Session(motor) as sesion:
        evaluar_las_dos(sesion)
        sesion.rollback()
        sesion.commit()
    assert encolados == [] and filas(motor) == []


def test_revertir_un_punto_de_guardado_no_pierde_las_alertas_anteriores(
    motor, dos_bajo_minimo, encolados
):
    with Session(motor) as sesion, Session(motor) as otra:
        alertas.evaluar(sesion, [sesion.get(Variante, CAMISETA)])
        # Otra transacción abre la alerta del jean antes: el punto de guardado de la segunda choca.
        otra.execute(
            text(
                "INSERT INTO alertas_stock (variante_id, stock_al_emitir, stock_minimo) "
                "VALUES (2, 3, 9)"
            )
        )
        otra.commit()
        alertas._abrir(sesion, sesion.get(Variante, JEAN))
        sesion.commit()
    assert encolados == [[1]] or encolados == [[2]]  # solo la alerta propia, una vez
    assert len(encolados) == 1 and len(encolados[0]) == 1


# ---------- Un fallo del aviso nunca tumba la operación ----------


def test_un_error_al_encolar_deja_la_venta_en_201_y_la_alerta_pendiente(
    api, admin, vendedor, jean_min2, monkeypatch
):
    def sin_hilos(motor, ids):
        raise RuntimeError("no se puede crear el hilo")

    monkeypatch.setattr(alertas, "_encolar", sin_hilos)

    assert vender(api, vendedor, JEAN).status_code == 201

    assert [a["estado_envio"] for a in listar(api, admin)["items"]] == ["pendiente"]


# ---------- n8n no contesta: el resto del lote no se reintenta ----------


def test_tras_un_fallo_de_red_el_resto_del_lote_queda_fallida_sin_reintentar(
    api, admin, dos_bajo_minimo, monkeypatch
):
    llamadas = []

    def sin_n8n(url, carga, secreto, timeout):
        llamadas.append(carga["alerta_id"])
        raise alertas.ErrorWebhook("n8n no respondió a tiempo", corte=True)

    monkeypatch.setattr(alertas, "publicar", sin_n8n)
    cuerpo = {"articulos": [{"variante_id": 1, "cantidad": 1}, {"variante_id": 2, "cantidad": 1}]}
    assert api.post("/api/ventas", json=cuerpo, headers=admin).status_code == 201

    items = listar(api, admin)["items"]
    assert len(llamadas) == 1  # solo se intentó la primera
    assert [(a["estado_envio"], a["error_envio"]) for a in items] == [
        ("fallida", "n8n no respondió a tiempo")
    ] * 2


def test_un_error_http_no_corta_el_lote(api, admin, dos_bajo_minimo, monkeypatch):
    llamadas = []

    def responde_500(url, carga, secreto, timeout):
        llamadas.append(carga["alerta_id"])
        raise alertas.ErrorWebhook("n8n respondió con HTTP 500")

    monkeypatch.setattr(alertas, "publicar", responde_500)
    cuerpo = {"articulos": [{"variante_id": 1, "cantidad": 1}, {"variante_id": 2, "cantidad": 1}]}
    assert api.post("/api/ventas", json=cuerpo, headers=admin).status_code == 201
    listar(api, admin)
    assert len(llamadas) == 2


# ---------- Arranque y cierre ----------


def insertar_pendiente(motor, variante_id, antiguedad_segundos):
    with motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO alertas_stock "
                "(variante_id, stock_al_emitir, stock_minimo, emitida_en) "
                "VALUES (:v, 1, 5, now() - make_interval(secs => :s))"
            ),
            {"v": variante_id, "s": antiguedad_segundos},
        )


def test_al_arrancar_las_pendientes_viejas_pasan_a_fallida_y_las_recientes_no(motor, tienda):
    insertar_pendiente(motor, JEAN, 600)
    insertar_pendiente(motor, CAMISETA, 5)

    assert alertas.marcar_interrumpidas(motor) == 1

    estados = {f["variante_id"]: (f["estado_envio"], f["error_envio"]) for f in filas(motor)}
    assert estados[JEAN] == ("fallida", "envío interrumpido")
    assert estados[CAMISETA] == ("pendiente", None)


def test_al_arrancar_no_toca_las_enviadas_ni_las_cerradas(motor, tienda):
    insertar_pendiente(motor, JEAN, 600)
    with motor.begin() as conexion:
        conexion.execute(
            text("UPDATE alertas_stock SET estado_envio = 'enviada', repuesta_en = now()")
        )
    assert alertas.marcar_interrumpidas(motor) == 0
    assert filas(motor)[0]["estado_envio"] == "enviada"


def test_la_api_arranca_aunque_la_base_no_este_disponible_o_falte_la_tabla(monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine

    from app.database import get_engine
    from app.main import crear_app

    sin_base = create_engine(
        "postgresql+psycopg://nadie@127.0.0.1:1/no_existe_test", connect_args={"connect_timeout": 1}
    )
    assert alertas.marcar_interrumpidas(sin_base) == 0  # sin excepción
    sin_base.dispose()

    app = crear_app()
    monkeypatch.setattr(
        "app.main.get_engine",
        lambda: create_engine(
            "postgresql+psycopg://nadie@127.0.0.1:1/no_existe_test",
            connect_args={"connect_timeout": 1},
        ),
    )
    with TestClient(app) as cliente:  # el arranque (lifespan) no falla
        assert cliente.get("/api/salud").status_code in (200, 503)
    assert get_engine is not None


def test_la_tabla_que_falta_no_impide_marcar(motor, monkeypatch):
    from sqlalchemy import create_engine

    class SinTabla(Exception):
        pass

    def falla(*args, **kwargs):
        raise SinTabla("relation alertas_stock does not exist")

    monkeypatch.setattr(Session, "execute", falla)
    assert alertas.marcar_interrumpidas(motor) == 0
    assert create_engine is not None


def test_cerrar_cancela_lo_que_no_empezo_y_no_espera_la_cola(motor, tienda, n8n):
    n8n.espera = threading.Event()  # los dos hilos quedan ocupados
    insertar_pendiente(motor, JEAN, 1)
    futuros = []
    for _ in range(3):
        alertas._encolar(motor, [1])
        futuros.append(alertas._futuros[-1])
    time.sleep(0.3)

    inicio = time.monotonic()
    alertas.cerrar()
    assert time.monotonic() - inicio < 2  # no esperó a los hilos
    assert futuros[2].cancelled()  # el que no había empezado
    n8n.espera.set()
    alertas.esperar_envios()
