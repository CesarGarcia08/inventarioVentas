"""Compras (issue #6): CA-M3-01 a CA-M3-04, todo o nada, validación, listados y concurrencia."""

import re
import threading

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session

from app.errores import ErrorApi
from app.models import Rol
from app.schemas.compras import CompraCrear
from app.schemas.comun import ID_MAXIMO
from app.schemas.inventario import AjusteCrear
from app.services import compras, inventario
from tests.conftest import verificar_stock_igual_a_movimientos
from tests.test_catalogo_productos import contar_selects

RUTA = "/api/compras"
RUTA_PROVEEDORES = "/api/proveedores"
RUTA_MOVIMIENTOS = "/api/inventario/movimientos"


def codigo(respuesta):
    return respuesta.json()["error"]["codigo"]


def campos(respuesta):
    return [problema["campo"] for problema in respuesta.json()["error"]["detalle"]]


@pytest.fixture
def proveedor(api, admin):
    respuesta = api.post(RUTA_PROVEEDORES, json={"nombre": "Textiles del Istmo"}, headers=admin)
    return respuesta.json()


@pytest.fixture
def producto(crear_producto):
    """Producto con costo 22.00 y venta 45.50."""
    return crear_producto()


@pytest.fixture
def variante(crear_variante, producto):
    """Variante `JEAN-32-NEG` (id 1) con stock 2."""
    return crear_variante(producto["id"], stock_inicial=2)


@pytest.fixture
def dos_variantes(crear_variante, producto):
    """Variantes 1 y 2, con stock 2 y 5."""
    return [
        crear_variante(producto["id"], sku=f"V-{n}", talla=str(n), stock_inicial=stock)
        for n, stock in [(1, 2), (2, 5)]
    ]


def articulo(variante_id, cantidad=10, costo="22.00"):
    return {"variante_id": variante_id, "cantidad": cantidad, "costo_unitario": costo}


def comprar(api, admin, proveedor_id, articulos, **extra):
    cuerpo = {"proveedor_id": proveedor_id, "articulos": articulos, **extra}
    return api.post(RUTA, json=cuerpo, headers=admin)


def contar(motor, tabla):
    with motor.connect() as conexion:
        return conexion.scalar(text(f"SELECT count(*) FROM {tabla}"))


def stocks(motor):
    with motor.connect() as conexion:
        return dict(conexion.execute(text("SELECT id, stock FROM variantes ORDER BY id")).all())


def estado(motor):
    """Todo lo que una compra podría tocar: para comprobar que no cambió."""
    with motor.connect() as conexion:
        return {
            "compras": conexion.execute(text("SELECT * FROM compras ORDER BY id")).all(),
            "detalle": conexion.execute(text("SELECT * FROM detalle_compra ORDER BY id")).all(),
            "movimientos": conexion.execute(
                text("SELECT * FROM movimientos_inventario ORDER BY id")
            ).all(),
            "variantes": conexion.execute(text("SELECT id, stock FROM variantes")).all(),
            "productos": conexion.execute(text("SELECT id, precio_costo FROM productos")).all(),
        }


# ---------- CA-M3-01: la compra aumenta el stock y genera el movimiento ----------


def test_ca_m3_01_compra_de_10_con_stock_2_deja_12_y_un_movimiento_entrada_compra(
    api, admin, motor, proveedor, variante
):
    respuesta = comprar(api, admin, proveedor["id"], [articulo(variante["id"])])

    assert respuesta.status_code == 201, respuesta.text
    assert api.get(f"/api/variantes/{variante['id']}", headers=admin).json()["stock"] == 12
    cuerpo = api.get(f"{RUTA_MOVIMIENTOS}?tipo=entrada_compra", headers=admin).json()
    assert cuerpo["total"] == 1
    movimiento = cuerpo["items"][0]
    compra_id = respuesta.json()["id"]
    assert movimiento["compra_id"] == compra_id
    assert movimiento["cantidad"] == 10
    assert movimiento["stock_resultante"] == 12
    assert movimiento["motivo"] == f"Compra #{compra_id}"
    assert movimiento["usuario"]["nombre"] == "Admin"
    assert (movimiento["venta_id"], movimiento["devolucion_id"]) == (None, None)
    verificar_stock_igual_a_movimientos(motor)


def test_la_respuesta_tiene_la_forma_de_api_md(api, admin, proveedor, variante):
    respuesta = comprar(
        api, admin, proveedor["id"], [articulo(variante["id"])], numero_documento="F-0091"
    )

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?-05:00", cuerpo.pop("fecha"))
    assert cuerpo == {
        "id": 1,
        "proveedor": {"id": 1, "nombre": "Textiles del Istmo"},
        "usuario": {"id": 1, "nombre": "Admin"},
        "numero_documento": "F-0091",
        "notas": None,
        "total": "220.00",
        "articulos": [
            {"variante_id": 1, "sku": "JEAN-32-NEG", "cantidad": 10, "costo_unitario": "22.00"}
        ],
    }


def test_varios_articulos_suman_el_total_y_dejan_un_movimiento_por_articulo(
    api, admin, motor, proveedor, dos_variantes
):
    respuesta = comprar(
        api,
        admin,
        proveedor["id"],
        [articulo(2, 3, "10.50"), articulo(1, 4, "7")],
        notas="  Pedido de diciembre ",
    )

    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["total"] == "59.50"  # 3 x 10.50 + 4 x 7.00
    assert cuerpo["notas"] == "Pedido de diciembre"
    assert [a["variante_id"] for a in cuerpo["articulos"]] == [2, 1]  # en el orden enviado
    assert [a["costo_unitario"] for a in cuerpo["articulos"]] == ["10.50", "7.00"]
    assert stocks(motor) == {1: 6, 2: 8}
    with motor.connect() as conexion:
        filas = conexion.execute(
            text(
                "SELECT variante_id, tipo, cantidad, stock_resultante, compra_id, usuario_id "
                "FROM movimientos_inventario WHERE tipo = 'entrada_compra' ORDER BY id"
            )
        ).all()
    assert sorted(filas) == [(1, "entrada_compra", 4, 6, 1, 1), (2, "entrada_compra", 3, 8, 1, 1)]
    verificar_stock_igual_a_movimientos(motor)


def test_el_costo_unitario_puede_ser_cero_y_el_dinero_se_normaliza(api, admin, proveedor, variante):
    respuesta = comprar(api, admin, proveedor["id"], [articulo(variante["id"], 1, "0")])

    assert respuesta.status_code == 201
    assert respuesta.json()["total"] == "0.00"
    assert respuesta.json()["articulos"][0]["costo_unitario"] == "0.00"


def test_los_importes_decimales_no_pierden_centavos(api, admin, proveedor, variante):
    respuesta = comprar(api, admin, proveedor["id"], [articulo(variante["id"], 3, "0.10")])

    assert respuesta.json()["total"] == "0.30"  # con float daría 0.30000000000000004


def test_dos_compras_seguidas_acumulan_el_stock(api, admin, motor, proveedor, variante):
    comprar(api, admin, proveedor["id"], [articulo(variante["id"], 10)])
    comprar(api, admin, proveedor["id"], [articulo(variante["id"], 5)])

    assert stocks(motor) == {1: 17}
    assert contar(motor, "compras") == 2
    verificar_stock_igual_a_movimientos(motor)


def test_numero_documento_y_notas_en_blanco_se_guardan_como_null(api, admin, proveedor, variante):
    cuerpo = comprar(
        api, admin, proveedor["id"], [articulo(variante["id"])], numero_documento=" ", notas="\n"
    ).json()

    assert (cuerpo["numero_documento"], cuerpo["notas"]) == (None, None)


def test_el_mismo_numero_de_documento_se_puede_repetir(api, admin, proveedor, variante):
    # La spec no pide unicidad: un documento mal digitado no debe impedir registrar la compra.
    for _ in range(2):
        respuesta = comprar(
            api, admin, proveedor["id"], [articulo(variante["id"], 1)], numero_documento="F-1"
        )
        assert respuesta.status_code == 201


def test_un_proveedor_inactivo_y_un_producto_inactivo_si_admiten_compras(
    api, admin, proveedor, variante, producto
):
    # La spec no prohíbe lo primero y RN-08 permite lo segundo.
    api.patch(f"{RUTA_PROVEEDORES}/{proveedor['id']}", json={"activo": False}, headers=admin)
    api.patch(f"/api/productos/{producto['id']}", json={"activo": False}, headers=admin)

    respuesta = comprar(api, admin, proveedor["id"], [articulo(variante["id"], 4)])

    assert respuesta.status_code == 201
    assert api.get(f"/api/variantes/{variante['id']}", headers=admin).json()["stock"] == 6


def test_se_acepta_el_total_y_la_cantidad_maximos(
    api, admin, motor, proveedor, producto, crear_variante
):
    variante = crear_variante(producto["id"], sku="MAX")  # stock 0

    costoso = comprar(api, admin, proveedor["id"], [articulo(variante["id"], 1, "9999999999.99")])
    assert costoso.status_code == 201
    assert costoso.json()["total"] == "9999999999.99"
    grande = comprar(api, admin, proveedor["id"], [articulo(variante["id"], ID_MAXIMO - 1, "0")])
    assert grande.status_code == 201
    assert stocks(motor) == {1: ID_MAXIMO}
    verificar_stock_igual_a_movimientos(motor)


# ---------- CA-M3-03: no cambia el costo del catálogo ----------


def test_ca_m3_03_una_compra_no_cambia_el_precio_costo_del_producto(
    api, admin, proveedor, producto, variante
):
    antes = api.get(f"/api/productos/{producto['id']}", headers=admin).json()

    comprar(api, admin, proveedor["id"], [articulo(variante["id"], 10, "99.00")])

    despues = api.get(f"/api/productos/{producto['id']}", headers=admin).json()
    assert despues["precio_costo"] == "22.00" == antes["precio_costo"]
    assert despues["variantes"][0]["precio_costo"] == "22.00"
    # No cambia ningún dato del producto (ni `actualizado_en`): solo el stock de su variante.
    antes["variantes"][0]["stock"] = 12
    assert despues == antes


# ---------- CA-M3-02 y todo o nada ----------


def test_ca_m3_02_variante_inexistente_en_el_segundo_articulo_da_404_y_no_guarda_nada(
    api, admin, motor, proveedor, variante
):
    antes = estado(motor)

    respuesta = comprar(api, admin, proveedor["id"], [articulo(variante["id"], 5), articulo(999)])

    assert respuesta.status_code == 404
    assert codigo(respuesta) == "NO_ENCONTRADO"
    assert respuesta.json()["error"]["detalle"] == {"recurso": "variante", "id": 999}
    assert estado(motor) == antes
    assert (contar(motor, "compras"), contar(motor, "detalle_compra")) == (0, 0)
    assert contar(motor, "movimientos_inventario") == 1  # solo el inventario inicial
    assert stocks(motor) == {1: 2}


def test_la_variante_inexistente_en_cualquier_posicion_o_fuera_de_rango_da_404(
    api, admin, motor, proveedor, variante
):
    antes = estado(motor)

    for inexistente in (999, ID_MAXIMO):
        for articulos in (
            [articulo(inexistente), articulo(variante["id"])],
            [articulo(variante["id"]), articulo(inexistente)],
        ):
            assert comprar(api, admin, proveedor["id"], articulos).status_code == 404

    assert estado(motor) == antes


def test_un_proveedor_inexistente_da_404_y_no_guarda_nada(api, admin, motor, variante):
    antes = estado(motor)

    for proveedor_id in (1, 999, ID_MAXIMO):
        respuesta = comprar(api, admin, proveedor_id, [articulo(variante["id"])])

        assert respuesta.status_code == 404
        assert respuesta.json()["error"]["detalle"] == {"recurso": "proveedor", "id": proveedor_id}
    assert estado(motor) == antes


def test_con_proveedor_y_variante_inexistentes_se_informa_primero_el_proveedor(
    api, admin, variante
):
    respuesta = comprar(api, admin, 999, [articulo(999)])

    assert respuesta.json()["error"]["detalle"] == {"recurso": "proveedor", "id": 999}


def test_un_fallo_despues_de_aplicar_los_movimientos_deshace_todo(
    api, admin, motor, proveedor, dos_variantes, monkeypatch
):
    """Se rompe a propósito el final de la compra: la transacción entera debe deshacerse."""
    antes = estado(motor)
    real = inventario.aplicar_movimientos

    def aplicar_y_fallar(*argumentos, **claves):
        real(*argumentos, **claves)  # ya hay compra, detalle, movimientos y stock nuevo
        raise RuntimeError("falla al final")

    monkeypatch.setattr(inventario, "aplicar_movimientos", aplicar_y_fallar)

    respuesta = comprar(api, admin, proveedor["id"], [articulo(1, 3), articulo(2, 4)])

    assert respuesta.status_code == 500
    assert codigo(respuesta) == "ERROR_INTERNO"
    assert estado(motor) == antes


def test_un_fallo_al_confirmar_deshace_todo(
    api, admin, motor, proveedor, dos_variantes, monkeypatch
):
    antes = estado(motor)

    def commit_que_falla(self):
        raise RuntimeError("falla el commit")

    monkeypatch.setattr(Session, "commit", commit_que_falla)
    respuesta = comprar(api, admin, proveedor["id"], [articulo(1, 3), articulo(2, 4)])
    monkeypatch.undo()

    assert respuesta.status_code == 500
    assert estado(motor) == antes


def test_el_servicio_deshace_aunque_quien_lo_llama_siga_usando_la_sesion(
    motor, nuevo_usuario, proveedor, producto, crear_variante
):
    admin_id = nuevo_usuario("otro@x.com", Rol.ADMINISTRADOR.value, "Otro").id
    crear_variante(producto["id"], sku="LLENO", stock_inicial=ID_MAXIMO)
    crear_variante(producto["id"], sku="NORMAL", talla="L", stock_inicial=1)
    antes = estado(motor)
    # La compra y el detalle ya se enviaron a la base cuando el servicio inventario rechaza el
    # stock resultante de la variante 1 (422).
    datos = CompraCrear.model_validate(
        {"proveedor_id": 1, "articulos": [articulo(2, 3), articulo(1, 1)]}
    )

    with Session(motor, expire_on_commit=False) as sesion:
        with pytest.raises(ErrorApi) as error:
            compras.registrar_compra(sesion, admin_id, datos)
        sesion.commit()  # aunque quien llama confirme después, no debe quedar nada

    assert error.value.status == 422
    assert estado(motor) == antes


def test_un_stock_resultante_fuera_de_rango_da_422_y_no_guarda_nada(
    api, admin, motor, proveedor, producto, crear_variante
):
    lleno = crear_variante(producto["id"], sku="LLENO", stock_inicial=ID_MAXIMO)
    normal = crear_variante(producto["id"], sku="NORMAL", talla="L", stock_inicial=1)
    antes = estado(motor)

    respuesta = comprar(
        api, admin, proveedor["id"], [articulo(normal["id"], 5), articulo(lleno["id"], 1)]
    )

    assert respuesta.status_code == 422
    assert codigo(respuesta) == "VALIDACION_FALLIDA"
    assert estado(motor) == antes


def test_un_total_que_no_cabe_en_la_base_da_422_y_no_guarda_nada(
    api, admin, motor, proveedor, variante
):
    antes = estado(motor)

    respuesta = comprar(api, admin, proveedor["id"], [articulo(variante["id"], 2, "9999999999.99")])

    assert respuesta.status_code == 422
    assert campos(respuesta) == ["articulos"]
    assert estado(motor) == antes


# ---------- Validación del cuerpo ----------

VALIDO = {"variante_id": 1, "cantidad": 1, "costo_unitario": "1.00"}


def con_articulo(**cambios):
    return {"proveedor_id": 1, "articulos": [{**VALIDO, **cambios}]}


def con_extra(**extra):
    return {"proveedor_id": 1, "articulos": [VALIDO], **extra}


CUERPOS_INVALIDOS = [
    ({"proveedor_id": 1}, ["articulos"]),
    ({"articulos": [VALIDO]}, ["proveedor_id"]),
    ({"proveedor_id": 1, "articulos": []}, ["articulos"]),
    ({"proveedor_id": 1, "articulos": None}, ["articulos"]),
    (  # más de 200 artículos
        {"proveedor_id": 1, "articulos": [{**VALIDO, "variante_id": i} for i in range(1, 202)]},
        ["articulos"],
    ),
    ({"proveedor_id": 1, "articulos": VALIDO}, ["articulos"]),
    ({"proveedor_id": 1, "articulos": [VALIDO, VALIDO]}, ["articulos"]),  # variante repetida
    ({"proveedor_id": 1, "articulos": [VALIDO, {**VALIDO, "cantidad": 7}]}, ["articulos"]),
    ({"proveedor_id": 0, "articulos": [VALIDO]}, ["proveedor_id"]),
    ({"proveedor_id": -1, "articulos": [VALIDO]}, ["proveedor_id"]),
    ({"proveedor_id": ID_MAXIMO + 1, "articulos": [VALIDO]}, ["proveedor_id"]),
    ({"proveedor_id": "1", "articulos": [VALIDO]}, ["proveedor_id"]),
    ({"proveedor_id": 1.0, "articulos": [VALIDO]}, ["proveedor_id"]),
    ({"proveedor_id": True, "articulos": [VALIDO]}, ["proveedor_id"]),
    ({"proveedor_id": None, "articulos": [VALIDO]}, ["proveedor_id"]),
    (con_articulo(variante_id=0), ["articulos.0.variante_id"]),
    (con_articulo(variante_id=ID_MAXIMO + 1), ["articulos.0.variante_id"]),
    (con_articulo(variante_id="1"), ["articulos.0.variante_id"]),
    (con_articulo(variante_id=True), ["articulos.0.variante_id"]),
    (con_articulo(cantidad=0), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=-3), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=1.5), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=2.0), ["articulos.0.cantidad"]),
    (con_articulo(cantidad="5"), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=True), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=None), ["articulos.0.cantidad"]),
    (con_articulo(cantidad=ID_MAXIMO + 1), ["articulos.0.cantidad"]),
    (con_articulo(costo_unitario=22), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario=22.5), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario=None), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario=True), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario="-1"), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario="1.234"), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario="abc"), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario="1e2"), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario="NaN"), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario="Infinity"), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario="+5"), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario="10000000000.00"), ["articulos.0.costo_unitario"]),
    (con_articulo(costo_unitario=""), ["articulos.0.costo_unitario"]),
    (
        {"proveedor_id": 1, "articulos": [{"variante_id": 1}]},
        ["articulos.0.cantidad", "articulos.0.costo_unitario"],
    ),
    (con_articulo(subtotal="1.00"), ["articulos.0.subtotal"]),
    (con_articulo(precio_costo="1.00"), ["articulos.0.precio_costo"]),
    (con_extra(total="1.00"), ["total"]),
    (con_extra(usuario_id=1), ["usuario_id"]),
    (con_extra(fecha="2026-12-14"), ["fecha"]),
    (con_extra(stock=5), ["stock"]),
    (con_extra(numero_documento="d" * 51), ["numero_documento"]),
    (con_extra(numero_documento=5), ["numero_documento"]),
    (con_extra(numero_documento="a\x00"), ["numero_documento"]),
    (con_extra(notas="n" * 2001), ["notas"]),
    (con_extra(notas="a\x00b"), ["notas"]),
    (con_extra(notas=5), ["notas"]),
]


@pytest.mark.parametrize(("cuerpo", "esperados"), CUERPOS_INVALIDOS)
def test_un_cuerpo_invalido_da_422_con_el_campo_correcto_y_no_guarda_nada(
    api, admin, motor, proveedor, variante, cuerpo, esperados
):
    antes = estado(motor)

    respuesta = api.post(RUTA, json=cuerpo, headers=admin)

    assert respuesta.status_code == 422, respuesta.text
    assert codigo(respuesta) == "VALIDACION_FALLIDA"
    assert campos(respuesta) == esperados
    assert estado(motor) == antes


def test_un_cuerpo_que_no_es_un_objeto_o_no_es_json_da_422(api, admin, motor, proveedor, variante):
    antes = estado(motor)
    cabeceras = {**admin, "Content-Type": "application/json"}

    for contenido in (b"{no es json", b"[]", b"5", b"null", b'"texto"', b""):
        respuesta = api.post(RUTA, content=contenido, headers=cabeceras)
        assert respuesta.status_code == 422, contenido
        assert codigo(respuesta) == "VALIDACION_FALLIDA"
    assert estado(motor) == antes


def test_la_variante_repetida_se_rechaza_sin_importar_el_orden_ni_los_otros_articulos(
    api, admin, motor, proveedor, dos_variantes
):
    antes = estado(motor)

    respuesta = comprar(
        api, admin, proveedor["id"], [articulo(1, 1), articulo(2, 1), articulo(1, 2)]
    )

    assert respuesta.status_code == 422
    assert campos(respuesta) == ["articulos"]
    assert estado(motor) == antes


def test_un_texto_con_sustituto_suelto_da_422(api, admin, motor, proveedor, variante):
    antes = estado(motor)
    cuerpo = (
        b'{"proveedor_id": 1, "notas": "a\\ud800b", "articulos": '
        b'[{"variante_id": 1, "cantidad": 1, "costo_unitario": "1.00"}]}'
    )

    respuesta = api.post(
        RUTA, content=cuerpo, headers={**admin, "Content-Type": "application/json"}
    )

    assert respuesta.status_code == 422
    assert campos(respuesta) == ["notas"]
    assert estado(motor) == antes


def test_numero_documento_y_notas_en_su_largo_maximo_se_aceptan(api, admin, proveedor, variante):
    respuesta = comprar(
        api,
        admin,
        proveedor["id"],
        [articulo(variante["id"])],
        numero_documento="d" * 50,
        notas="n" * 2000,
    )

    assert respuesta.status_code == 201


def test_un_422_no_repite_los_valores_enviados(api, admin, proveedor, variante):
    respuesta = comprar(api, admin, proveedor["id"], [articulo(variante["id"], 1, "secreto-costo")])

    assert respuesta.status_code == 422
    assert "secreto-costo" not in respuesta.text


# ---------- Permisos (CA-M3-04) ----------


def test_ca_m3_04_el_vendedor_recibe_403_en_todas_las_rutas_y_no_cambia_nada(
    api, vendedor, motor, proveedor, variante
):
    antes = estado(motor)
    valido = {"proveedor_id": 1, "articulos": [articulo(variante["id"])]}

    pedidos = [
        api.get(RUTA, headers=vendedor),
        api.get(f"{RUTA}?proveedor_id=1&desde=2026-01-01", headers=vendedor),
        api.get(f"{RUTA}/1", headers=vendedor),
        api.get(f"{RUTA}/999", headers=vendedor),
        api.post(RUTA, json=valido, headers=vendedor),
        api.post(RUTA, json={}, headers=vendedor),  # el rol se revisa antes que el cuerpo
        api.post(RUTA, json={**valido, "proveedor_id": 999}, headers=vendedor),
    ]

    for respuesta in pedidos:
        assert respuesta.status_code == 403, respuesta.text
        assert codigo(respuesta) == "PERMISO_DENEGADO"
        assert "costo_unitario" not in respuesta.text
    assert estado(motor) == antes


def test_sin_token_o_con_token_malo_da_401(api, variante):
    sin_token = [api.get(RUTA), api.get(f"{RUTA}/1"), api.post(RUTA, json={})]
    malo = api.get(RUTA, headers={"Authorization": "Bearer basura"})

    for respuesta in (*sin_token, malo):
        assert respuesta.status_code == 401
        assert respuesta.headers["www-authenticate"] == "Bearer"
    assert [codigo(r) for r in sin_token] == ["NO_AUTENTICADO"] * 3
    assert codigo(malo) == "TOKEN_INVALIDO"


def test_no_hay_rutas_para_editar_ni_borrar_compras(api, admin, proveedor, variante):
    compra = comprar(api, admin, proveedor["id"], [articulo(variante["id"])]).json()

    for metodo in (api.put, api.patch, api.delete):
        respuesta = metodo(f"{RUTA}/{compra['id']}", headers=admin)
        assert respuesta.status_code == 405
        assert codigo(respuesta) == "METODO_NO_PERMITIDO"
    assert api.delete(RUTA, headers=admin).status_code == 405


# ---------- GET /api/compras/{id} ----------


def test_obtener_una_compra_devuelve_lo_mismo_que_el_post(api, admin, proveedor, dos_variantes):
    creada = comprar(
        api, admin, proveedor["id"], [articulo(1, 2, "3.00"), articulo(2, 1, "4.50")], notas="x"
    ).json()

    obtenida = api.get(f"{RUTA}/{creada['id']}", headers=admin)

    assert obtenida.status_code == 200
    assert obtenida.json() == creada
    assert [a["sku"] for a in creada["articulos"]] == ["V-1", "V-2"]


def test_obtener_una_compra_inexistente_da_404_con_detalle(api, admin):
    for id_ in (1, 999, ID_MAXIMO, ID_MAXIMO + 1, 10**30):
        respuesta = api.get(f"{RUTA}/{id_}", headers=admin)

        assert respuesta.status_code == 404
        assert respuesta.json()["error"]["detalle"] == {"recurso": "compra", "id": id_}


def test_un_id_que_no_es_numero_da_422(api, admin):
    assert api.get(f"{RUTA}/abc", headers=admin).status_code == 422


# ---------- Listado ----------


def ids(cuerpo):
    return [c["id"] for c in cuerpo["items"]]


def listar(api, admin, consulta=""):
    respuesta = api.get(f"{RUTA}{consulta}", headers=admin)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


@pytest.fixture
def historial(api, admin, motor, proveedor, dos_variantes):
    """Cinco compras. Fechas (hora de Panamá): 13/12 07:00, 13/12 23:59:59, 14/12 00:00,
    14/12 23:30 y 15/12 00:00. Proveedores: compras 1, 2 y 5 del primero; 3 y 4 del segundo."""
    segundo = api.post(RUTA_PROVEEDORES, json={"nombre": "Otro"}, headers=admin).json()
    for n, proveedor_id in enumerate([1, 1, segundo["id"], segundo["id"], 1], start=1):
        assert comprar(api, admin, proveedor_id, [articulo(n % 2 + 1, n)]).status_code == 201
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
                text("UPDATE compras SET fecha = :f WHERE id = :id"), {"f": fecha, "id": n}
            )
    return {"segundo": segundo["id"]}


def test_el_listado_va_del_mas_reciente_al_mas_antiguo_sin_articulos(api, admin, historial):
    cuerpo = listar(api, admin)

    assert ids(cuerpo) == [5, 4, 3, 2, 1]
    assert (cuerpo["total"], cuerpo["pagina"], cuerpo["tamano"]) == (5, 1, 20)
    primero = cuerpo["items"][0]
    assert set(primero) == {
        "id",
        "proveedor",
        "usuario",
        "fecha",
        "numero_documento",
        "notas",
        "total",
    }
    assert primero["fecha"] == "2026-12-15T00:00:00-05:00"
    assert primero["total"] == "110.00"  # 5 x 22.00
    assert primero["proveedor"] == {"id": 1, "nombre": "Textiles del Istmo"}
    assert primero["usuario"] == {"id": 1, "nombre": "Admin"}


def test_filtro_por_proveedor(api, admin, historial):
    assert ids(listar(api, admin, "?proveedor_id=1")) == [5, 2, 1]
    assert ids(listar(api, admin, f"?proveedor_id={historial['segundo']}")) == [4, 3]
    assert listar(api, admin, "?proveedor_id=999") == {
        "items": [],
        "total": 0,
        "pagina": 1,
        "tamano": 20,
    }


def test_las_fechas_son_dias_de_panama_e_inclusivos(api, admin, historial):
    # El día 14 de Panamá va de 05:00 UTC del 14 a 04:59:59 UTC del 15.
    assert ids(listar(api, admin, "?desde=2026-12-14&hasta=2026-12-14")) == [4, 3]
    assert ids(listar(api, admin, "?desde=2026-12-14")) == [5, 4, 3]
    assert ids(listar(api, admin, "?hasta=2026-12-13")) == [2, 1]
    assert ids(listar(api, admin, "?desde=2026-12-13&hasta=2026-12-15")) == [5, 4, 3, 2, 1]
    assert ids(listar(api, admin, "?desde=2026-12-16")) == []
    assert listar(api, admin, "?desde=0001-01-01&hasta=9999-12-31")["total"] == 5
    assert listar(api, admin, "?desde=9999-12-31")["total"] == 0


def test_filtros_combinados_y_paginacion(api, admin, historial):
    combinado = listar(api, admin, "?proveedor_id=1&desde=2026-12-14")
    assert (ids(combinado), combinado["total"]) == ([5], 1)

    pagina = listar(api, admin, "?tamano=2&pagina=2")
    assert (ids(pagina), pagina["total"], pagina["pagina"], pagina["tamano"]) == ([3, 2], 5, 2, 2)
    assert ids(listar(api, admin, "?tamano=2&pagina=3")) == [1]
    vacia = listar(api, admin, "?pagina=9")
    assert (vacia["items"], vacia["total"]) == ([], 5)
    assert ids(listar(api, admin, "?proveedor_id=1&tamano=2&pagina=2")) == [1]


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
        "?proveedor_id=0",
        "?proveedor_id=2147483648",
        "?proveedor_id=abc",
        "?tamano=0",
        "?tamano=101",
        "?pagina=0",
        "?pagina=1000001",
    ],
)
def test_filtros_invalidos_dan_422(api, admin, consulta):
    assert api.get(f"{RUTA}{consulta}", headers=admin).status_code == 422


def test_el_listado_no_hace_una_consulta_por_fila(api, admin, motor, historial):
    una = contar_selects(motor, lambda: api.get(f"{RUTA}?tamano=1", headers=admin))
    todas = contar_selects(motor, lambda: api.get(RUTA, headers=admin))

    assert una == todas


def test_detallar_una_compra_no_hace_una_consulta_por_articulo(
    api, admin, motor, proveedor, producto, crear_variante
):
    for n in range(8):
        crear_variante(producto["id"], sku=f"M-{n}", talla=str(n))
    uno = comprar(api, admin, proveedor["id"], [articulo(1)]).json()
    ocho = comprar(api, admin, proveedor["id"], [articulo(n) for n in range(1, 9)]).json()

    consultas_uno = contar_selects(motor, lambda: api.get(f"{RUTA}/{uno['id']}", headers=admin))
    consultas_ocho = contar_selects(motor, lambda: api.get(f"{RUTA}/{ocho['id']}", headers=admin))

    assert consultas_uno == consultas_ocho


# ---------- Concurrencia ----------


def comprar_en_sesion(motor, usuario_id, articulos, proveedor_id=1):
    datos = CompraCrear.model_validate({"proveedor_id": proveedor_id, "articulos": articulos})
    with Session(motor, expire_on_commit=False) as sesion:
        return compras.registrar_compra(sesion, usuario_id, datos)


def test_dos_compras_de_la_misma_variante_a_la_vez_suman_las_dos(
    motor, nuevo_usuario, proveedor, variante
):
    usuario_id = nuevo_usuario("c@x.com", Rol.ADMINISTRADOR.value, "C").id
    errores = []

    def correr(barrera, cantidad):
        try:
            barrera.wait(timeout=10)
            comprar_en_sesion(motor, usuario_id, [articulo(1, cantidad)])
        except Exception as error:  # noqa: BLE001 - se informa al terminar
            errores.append(error)

    for ronda in range(10):
        barrera = threading.Barrier(2)
        hilos = [threading.Thread(target=correr, args=(barrera, c)) for c in (10, 7)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(timeout=20)
        assert not any(hilo.is_alive() for hilo in hilos), "se quedaron esperando (bloqueo)"
        assert errores == []
        assert stocks(motor) == {1: 2 + 17 * (ronda + 1)}

    assert contar(motor, "compras") == 20
    assert contar(motor, "detalle_compra") == 20
    verificar_stock_igual_a_movimientos(motor)


def test_compras_con_las_variantes_en_orden_opuesto_no_se_bloquean_entre_si(
    motor, nuevo_usuario, proveedor, producto, crear_variante
):
    usuario_id = nuevo_usuario("c@x.com", Rol.ADMINISTRADOR.value, "C").id
    for n in (1, 2, 3):
        crear_variante(producto["id"], sku=f"V-{n}", talla=str(n))
    errores = []

    def correr(orden, barrera):
        try:
            barrera.wait(timeout=10)
            comprar_en_sesion(motor, usuario_id, [articulo(i, 1) for i in orden])
        except Exception as error:  # noqa: BLE001 - se informa al terminar
            errores.append(error)

    for _ in range(20):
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
    assert stocks(motor) == {1: 40, 2: 40, 3: 40}
    verificar_stock_igual_a_movimientos(motor)


def test_compras_y_ajustes_a_la_vez_mantienen_stock_igual_a_movimientos(
    motor, nuevo_usuario, proveedor, variante
):
    usuario_id = nuevo_usuario("c@x.com", Rol.ADMINISTRADOR.value, "C").id
    resultados = []

    def comprar_una():
        try:
            comprar_en_sesion(motor, usuario_id, [articulo(1, 3)])
            resultados.append("compra")
        except Exception as error:  # noqa: BLE001 - se informa al terminar
            resultados.append(error)

    def descontar():
        with Session(motor, expire_on_commit=False) as sesion:
            try:
                ajuste = AjusteCrear(variante_id=1, tipo="dano", cantidad=1, motivo="Daño")
                inventario.ajustar_inventario(sesion, usuario_id, ajuste)
                sesion.commit()
                resultados.append("ajuste")
            except ErrorApi as error:
                resultados.append(error.codigo)

    hilos = [threading.Thread(target=comprar_una) for _ in range(10)] + [
        threading.Thread(target=descontar) for _ in range(10)
    ]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)

    assert resultados.count("compra") == 10, resultados
    assert all(r in ("compra", "ajuste", "STOCK_INSUFICIENTE") for r in resultados), resultados
    assert stocks(motor)[1] == 2 + 30 - resultados.count("ajuste")
    verificar_stock_igual_a_movimientos(motor)


def test_una_compra_fallida_a_la_vez_que_una_buena_no_afecta_a_la_buena(
    motor, nuevo_usuario, proveedor, dos_variantes
):
    usuario_id = nuevo_usuario("c@x.com", Rol.ADMINISTRADOR.value, "C").id
    resultados = []

    def correr(articulos):
        try:
            comprar_en_sesion(motor, usuario_id, articulos)
            resultados.append("ok")
        except ErrorApi as error:
            resultados.append(error.status)

    hilos = [
        threading.Thread(target=correr, args=([articulo(1, 5), articulo(2, 5)],)),
        threading.Thread(target=correr, args=([articulo(1, 100), articulo(999, 1)],)),
    ]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=20)

    assert sorted(map(str, resultados)) == ["404", "ok"]
    assert stocks(motor) == {1: 7, 2: 10}
    assert (contar(motor, "compras"), contar(motor, "detalle_compra")) == (1, 2)
    verificar_stock_igual_a_movimientos(motor)


# ---------- Invariante CA-M6-02 con compras mezcladas ----------


def test_stock_igual_a_movimientos_tras_compras_ajustes_y_compras_fallidas(
    api, admin, motor, proveedor, dos_variantes
):
    comprar(api, admin, proveedor["id"], [articulo(1, 10), articulo(2, 4)])
    comprar(api, admin, proveedor["id"], [articulo(1, 3), articulo(999, 1)])  # falla: 404
    api.post(
        "/api/inventario/ajustes",
        json={"variante_id": 1, "tipo": "dano", "cantidad": 4, "motivo": "Manchada"},
        headers=admin,
    )
    comprar(api, admin, proveedor["id"], [articulo(2, 6)])
    comprar(api, admin, proveedor["id"], [articulo(2, 6), articulo(2, 1)])  # falla: repetida
    api.post(
        "/api/inventario/ajustes",
        json={"variante_id": 2, "tipo": "conteo", "stock_contado": 3, "motivo": "Conteo"},
        headers=admin,
    )

    assert stocks(motor) == {1: 8, 2: 3}
    verificar_stock_igual_a_movimientos(motor)


# ---------- La base ----------


@pytest.fixture
def con_compra(motor, nuevo_usuario, proveedor, dos_variantes):
    """Compra 1 con la variante 1; usuario 1, proveedor 1 y variantes 1 y 2."""
    nuevo_usuario("base@x.com", Rol.ADMINISTRADOR.value, "Base")
    with motor.begin() as conexion:
        conexion.execute(
            text("INSERT INTO compras (proveedor_id, usuario_id, total) VALUES (1, 2, 22)")
        )
        conexion.execute(
            text(
                "INSERT INTO detalle_compra (compra_id, variante_id, cantidad, costo_unitario) "
                "VALUES (1, 1, 1, 22)"
            )
        )
    return motor


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO compras (proveedor_id, usuario_id, total) VALUES (1, 2, -1)",
        "INSERT INTO compras (proveedor_id, usuario_id, total) VALUES (999, 2, 0)",
        "INSERT INTO compras (proveedor_id, usuario_id, total) VALUES (1, 999, 0)",
        "INSERT INTO compras (proveedor_id, usuario_id) VALUES (1, 2)",  # total obligatorio
        "INSERT INTO compras (proveedor_id, usuario_id, total) VALUES (1, 2, 10000000000)",
        "INSERT INTO detalle_compra (compra_id, variante_id, cantidad, costo_unitario) "
        "VALUES (1, 1, 1, 5)",  # la variante ya está en la compra
        "INSERT INTO detalle_compra (compra_id, variante_id, cantidad, costo_unitario) "
        "VALUES (1, 2, 0, 5)",
        "INSERT INTO detalle_compra (compra_id, variante_id, cantidad, costo_unitario) "
        "VALUES (1, 2, -1, 5)",
        "INSERT INTO detalle_compra (compra_id, variante_id, cantidad, costo_unitario) "
        "VALUES (1, 2, 1, -0.01)",
        "INSERT INTO detalle_compra (compra_id, variante_id, cantidad, costo_unitario) "
        "VALUES (1, 999, 1, 5)",
        "INSERT INTO detalle_compra (compra_id, variante_id, cantidad, costo_unitario) "
        "VALUES (999, 2, 1, 5)",
        "DELETE FROM compras WHERE id = 1",  # tiene detalle
        "DELETE FROM proveedores WHERE id = 1",
        "DELETE FROM variantes WHERE id = 1",
        "DELETE FROM usuarios WHERE id = 2",
        # `entrada_compra` con una compra que no existe: desde la migración 0004 la base lo rechaza
        "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad, "
        "stock_resultante, motivo, compra_id) "
        "VALUES (1, 2, 'entrada_compra', 1, 3, 'Compra #9', 999)",
    ],
)
def test_la_base_rechaza_lo_que_las_reglas_prohiben(con_compra, sql):  # DataError: no cabe
    with pytest.raises((IntegrityError, DataError)), con_compra.begin() as conexion:
        conexion.execute(text(sql))


def test_la_base_acepta_un_detalle_con_costo_cero_y_un_movimiento_con_compra_real(con_compra):
    with con_compra.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO detalle_compra (compra_id, variante_id, cantidad, costo_unitario) "
                "VALUES (1, 2, 1, 0)"
            )
        )
        conexion.execute(
            text(
                "INSERT INTO movimientos_inventario (variante_id, usuario_id, tipo, cantidad, "
                "stock_resultante, motivo, compra_id) "
                "VALUES (1, 2, 'entrada_compra', 1, 3, 'Compra #1', 1)"
            )
        )


def test_no_se_puede_borrar_una_compra_que_origino_movimientos(
    api, admin, motor, proveedor, variante
):
    compra = comprar(api, admin, proveedor["id"], [articulo(variante["id"])]).json()
    with motor.begin() as conexion:
        conexion.execute(text("DELETE FROM detalle_compra"))

    with pytest.raises(IntegrityError), motor.begin() as conexion:
        conexion.execute(text("DELETE FROM compras WHERE id = :id"), {"id": compra["id"]})
