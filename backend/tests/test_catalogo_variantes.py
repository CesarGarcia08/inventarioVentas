"""Variantes: SKU, combinación única, stock inicial en 0, filtros y visibilidad."""

import pytest
from sqlalchemy import text

from tests.test_catalogo_productos import contar_selects


def poner_stock(motor, variante_id, stock):
    """Prepara datos directo en la base: aún no hay movimientos de inventario (issue #5)."""
    with motor.begin() as conexion:
        conexion.execute(
            text("UPDATE variantes SET stock = :s WHERE id = :id"), {"s": stock, "id": variante_id}
        )


def codigo(respuesta):
    return respuesta.json()["error"]["codigo"]


# ---------- Alta ----------


def test_crear_variante_devuelve_el_objeto_completo_con_stock_cero(
    api, admin, crear_producto, crear_variante
):
    producto = crear_producto("Jean slim", costo="22.00", venta="45.50")

    variante = crear_variante(producto["id"], stock_minimo=3)

    assert variante == {
        "id": 1,
        "sku": "JEAN-32-NEG",
        "producto": {"id": producto["id"], "nombre": "Jean slim", "activo": True},
        "categoria": producto["categoria"],
        "talla": "32",
        "color": "negro",
        "stock": 0,
        "stock_minimo": 3,
        "precio_venta": "45.50",
        "precio_costo": "22.00",
    }


def test_stock_minimo_es_opcional_y_vale_cero(crear_producto, crear_variante):
    assert crear_variante(crear_producto()["id"])["stock_minimo"] == 0


def test_ca_m2_01_sku_repetido_da_409_sku_duplicado(api, admin, crear_producto, crear_variante):
    producto = crear_producto()
    crear_variante(producto["id"], sku="JEAN-32-NEG")

    respuesta = api.post(
        f"/api/productos/{producto['id']}/variantes",
        json={"sku": "JEAN-32-NEG", "talla": "34", "color": "azul"},
        headers=admin,
    )

    assert respuesta.status_code == 409
    assert codigo(respuesta) == "SKU_DUPLICADO"


def test_el_sku_es_unico_en_todo_el_catalogo_no_solo_por_producto(
    api, admin, crear_producto, crear_variante
):
    crear_variante(crear_producto("A")["id"], sku="X-1")
    otro = crear_producto("B")

    respuesta = api.post(
        f"/api/productos/{otro['id']}/variantes",
        json={"sku": "X-1", "talla": "M", "color": "rojo"},
        headers=admin,
    )

    assert codigo(respuesta) == "SKU_DUPLICADO"


@pytest.mark.parametrize("repetido", [" jean-32-neg ", "jean-32-neg", "Jean-32-Neg"])
def test_ca_m2_07_el_sku_se_compara_ya_normalizado(
    api, admin, crear_producto, crear_variante, repetido
):
    producto = crear_producto()
    crear_variante(producto["id"], sku="JEAN-32-NEG")

    respuesta = api.post(
        f"/api/productos/{producto['id']}/variantes",
        json={"sku": repetido, "talla": "34", "color": "azul"},
        headers=admin,
    )

    assert codigo(respuesta) == "SKU_DUPLICADO"


def test_ca_m2_07_un_sku_nuevo_se_guarda_recortado_y_en_mayusculas(
    api, admin, crear_producto, crear_variante
):
    variante = crear_variante(crear_producto()["id"], sku=" abc-1 ")

    assert variante["sku"] == "ABC-1"
    assert api.get(f"/api/variantes/{variante['id']}", headers=admin).json()["sku"] == "ABC-1"


@pytest.mark.parametrize(
    ("talla", "color"), [("32", "negro"), (" 32 ", " NEGRO "), ("32", "Negro")]
)
def test_ca_m2_02_misma_combinacion_con_otro_sku_da_409_variante_duplicada(
    api, admin, crear_producto, crear_variante, talla, color
):
    producto = crear_producto()
    crear_variante(producto["id"], sku="A-1", talla="32", color="negro")

    respuesta = api.post(
        f"/api/productos/{producto['id']}/variantes",
        json={"sku": "B-2", "talla": talla, "color": color},
        headers=admin,
    )

    assert respuesta.status_code == 409
    assert codigo(respuesta) == "VARIANTE_DUPLICADA"


def test_la_talla_se_compara_sin_distinguir_mayusculas(api, admin, crear_producto, crear_variante):
    producto = crear_producto()
    crear_variante(producto["id"], sku="A-1", talla="M", color="rojo")

    respuesta = api.post(
        f"/api/productos/{producto['id']}/variantes",
        json={"sku": "A-2", "talla": "m", "color": "rojo"},
        headers=admin,
    )

    assert codigo(respuesta) == "VARIANTE_DUPLICADA"


def test_la_misma_talla_y_color_en_otro_producto_es_valida(crear_producto, crear_variante):
    crear_variante(crear_producto("A")["id"], sku="A-1")
    crear_variante(crear_producto("B")["id"], sku="B-1")  # misma talla y color, otro producto


def test_si_chocan_el_sku_y_la_combinacion_la_respuesta_es_sku_duplicado(
    api, admin, crear_producto, crear_variante
):
    producto = crear_producto()
    crear_variante(producto["id"], sku="A-1", talla="M", color="rojo")

    respuesta = api.post(
        f"/api/productos/{producto['id']}/variantes",
        json={"sku": "a-1", "talla": "m", "color": "ROJO"},
        headers=admin,
    )

    assert respuesta.status_code == 409
    assert codigo(respuesta) == "SKU_DUPLICADO"


def test_despues_de_un_conflicto_se_puede_seguir_creando(
    api, admin, crear_producto, crear_variante
):
    producto = crear_producto()
    crear_variante(producto["id"], sku="A-1")
    api.post(
        f"/api/productos/{producto['id']}/variantes",
        json={"sku": "A-1", "talla": "L", "color": "rojo"},
        headers=admin,
    )

    assert crear_variante(producto["id"], sku="A-2", talla="L")["sku"] == "A-2"


def test_crear_variante_de_un_producto_que_no_existe_da_404(api, admin):
    respuesta = api.post(
        "/api/productos/999/variantes",
        json={"sku": "A", "talla": "M", "color": "rojo"},
        headers=admin,
    )
    assert respuesta.status_code == 404
    assert respuesta.json()["error"]["detalle"] == {"recurso": "producto", "id": 999}


def test_se_pueden_crear_variantes_de_un_producto_inactivo(
    api, admin, crear_producto, crear_variante
):
    producto = crear_producto()
    api.patch(f"/api/productos/{producto['id']}", json={"activo": False}, headers=admin)
    assert crear_variante(producto["id"])["producto"]["activo"] is False


# ---------- CA-M2-04 (parte de #4): el stock no se escribe a mano ----------


def test_ca_m2_04_la_variante_nueva_tiene_stock_cero_y_el_stock_no_se_edita(
    api, admin, crear_producto, crear_variante
):
    variante = crear_variante(crear_producto()["id"])

    consulta = api.get(f"/api/variantes/{variante['id']}", headers=admin).json()
    assert consulta["stock"] == 0
    for campo in ("stock", "stock_inicial"):
        respuesta = api.patch(f"/api/variantes/{variante['id']}", json={campo: 5}, headers=admin)
        assert respuesta.status_code == 422
        assert respuesta.json()["error"]["detalle"] == [
            {"campo": campo, "problema": "Campo no permitido."}
        ]
    assert api.get(f"/api/variantes/{variante['id']}", headers=admin).json()["stock"] == 0


@pytest.mark.parametrize("campo", ["stock", "stock_inicial"])
def test_crear_con_stock_o_stock_inicial_da_422_hasta_el_issue_5(api, admin, crear_producto, campo):
    producto = crear_producto()
    respuesta = api.post(
        f"/api/productos/{producto['id']}/variantes",
        json={"sku": "A-1", "talla": "M", "color": "rojo", campo: 5},
        headers=admin,
    )
    assert respuesta.status_code == 422
    assert api.get("/api/variantes", headers=admin).json()["total"] == 0


# ---------- Validación ----------


@pytest.mark.parametrize(
    "cambio",
    [
        {"sku": ""},
        {"sku": "   "},
        {"sku": "x" * 41},
        {"sku": "ß" * 21},  # en mayúsculas ocupa 42 caracteres
        {"sku": "A\x00B"},
        {"sku": None},
        {"sku": 5},
        {"talla": " "},
        {"talla": "x" * 21},
        {"talla": "a\x00"},
        {"talla": None},
        {"color": " "},
        {"color": "x" * 31},
        {"color": "a\x00"},
        {"color": None},
        {"stock_minimo": -1},
        {"stock_minimo": 2**31},
        {"stock_minimo": 10**30},
        {"stock_minimo": 5.0},
        {"stock_minimo": 2.5},
        {"stock_minimo": "3"},
        {"stock_minimo": True},
        {"stock_minimo": None},
        {"producto_id": 1},
    ],
)
def test_crear_variante_con_datos_invalidos_da_422_y_nunca_500(api, admin, crear_producto, cambio):
    producto = crear_producto()
    cuerpo = {"sku": "A-1", "talla": "M", "color": "rojo", **cambio}

    respuesta = api.post(f"/api/productos/{producto['id']}/variantes", json=cuerpo, headers=admin)

    assert respuesta.status_code == 422
    assert codigo(respuesta) == "VALIDACION_FALLIDA"


def test_un_texto_con_sustituto_suelto_da_422(api, admin, crear_producto):
    producto = crear_producto()
    cuerpo = b'{"sku": "A-1", "talla": "M", "color": "\\ud800"}'

    respuesta = api.post(
        f"/api/productos/{producto['id']}/variantes",
        content=cuerpo,
        headers={**admin, "Content-Type": "application/json"},
    )

    assert respuesta.status_code == 422


def test_los_limites_exactos_se_aceptan(crear_producto, crear_variante):
    variante = crear_variante(
        crear_producto()["id"],
        sku="s" * 40,
        talla="t" * 20,
        color="c" * 30,
        stock_minimo=2147483647,
    )
    assert variante["stock_minimo"] == 2147483647


def test_faltan_campos_obligatorios(api, admin, crear_producto):
    producto = crear_producto()
    respuesta = api.post(f"/api/productos/{producto['id']}/variantes", json={}, headers=admin)
    campos = {d["campo"] for d in respuesta.json()["error"]["detalle"]}
    assert campos == {"sku", "talla", "color"}


# ---------- Edición ----------


def test_patch_cambia_solo_lo_enviado(api, admin, crear_producto, crear_variante):
    variante = crear_variante(crear_producto()["id"], stock_minimo=3)

    respuesta = api.patch(
        f"/api/variantes/{variante['id']}",
        json={"stock_minimo": 7, "sku": " nuevo-1 "},
        headers=admin,
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {**variante, "stock_minimo": 7, "sku": "NUEVO-1"}


@pytest.mark.parametrize(
    "cuerpo", [{}, {"sku": None}, {"talla": None}, {"color": None}, {"stock_minimo": None}]
)
def test_patch_vacio_o_con_null_da_422(api, admin, crear_producto, crear_variante, cuerpo):
    variante = crear_variante(crear_producto()["id"])
    respuesta = api.patch(f"/api/variantes/{variante['id']}", json=cuerpo, headers=admin)
    assert respuesta.status_code == 422


def test_patch_con_sku_de_otra_variante_da_409(api, admin, crear_producto, crear_variante):
    producto = crear_producto()
    crear_variante(producto["id"], sku="A-1", talla="M")
    segunda = crear_variante(producto["id"], sku="A-2", talla="L")

    respuesta = api.patch(f"/api/variantes/{segunda['id']}", json={"sku": " a-1"}, headers=admin)

    assert codigo(respuesta) == "SKU_DUPLICADO"


def test_patch_con_la_combinacion_de_otra_variante_da_409(
    api, admin, crear_producto, crear_variante
):
    producto = crear_producto()
    crear_variante(producto["id"], sku="A-1", talla="M", color="rojo")
    segunda = crear_variante(producto["id"], sku="A-2", talla="L", color="rojo")

    respuesta = api.patch(f"/api/variantes/{segunda['id']}", json={"talla": "m"}, headers=admin)

    assert codigo(respuesta) == "VARIANTE_DUPLICADA"
    assert api.get(f"/api/variantes/{segunda['id']}", headers=admin).json()["talla"] == "L"


def test_patch_si_chocan_sku_y_combinacion_da_sku_duplicado(
    api, admin, crear_producto, crear_variante
):
    producto = crear_producto()
    crear_variante(producto["id"], sku="A-1", talla="M", color="rojo")
    segunda = crear_variante(producto["id"], sku="A-2", talla="L", color="azul")

    respuesta = api.patch(
        f"/api/variantes/{segunda['id']}",
        json={"sku": "a-1", "talla": "M", "color": "ROJO"},
        headers=admin,
    )

    assert codigo(respuesta) == "SKU_DUPLICADO"


def test_patch_con_los_mismos_valores_de_la_propia_variante_es_valido(
    api, admin, crear_producto, crear_variante
):
    variante = crear_variante(crear_producto()["id"], sku="A-1", talla="M", color="rojo")
    respuesta = api.patch(
        f"/api/variantes/{variante['id']}",
        json={"sku": "a-1", "talla": "m", "color": "ROJO"},
        headers=admin,
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["sku"] == "A-1"


@pytest.mark.parametrize("id_", [999, 0, -1, 2**31, 10**30])
def test_variante_inexistente_o_fuera_de_rango_da_404(api, admin, id_):
    for metodo, cuerpo in [("get", None), ("patch", {"stock_minimo": 1})]:
        respuesta = api.request(metodo, f"/api/variantes/{id_}", json=cuerpo, headers=admin)
        assert respuesta.status_code == 404
        assert respuesta.json()["error"]["detalle"] == {"recurso": "variante", "id": id_}


def test_el_vendedor_no_puede_editar_variantes(api, vendedor, crear_producto, crear_variante):
    variante = crear_variante(crear_producto()["id"])
    respuesta = api.patch(
        f"/api/variantes/{variante['id']}", json={"stock_minimo": 1}, headers=vendedor
    )
    assert respuesta.status_code == 403


def test_las_variantes_exigen_sesion(api, crear_producto, crear_variante):
    variante = crear_variante(crear_producto()["id"])
    assert api.get("/api/variantes").status_code == 401
    assert api.get(f"/api/variantes/{variante['id']}").status_code == 401


# ---------- Vista del vendedor ----------


def test_el_vendedor_ve_la_variante_con_precio_de_venta_y_stock_sin_costo(
    api, vendedor, motor, crear_producto, crear_variante
):
    producto = crear_producto(costo="22.00", venta="45.50")
    variante = crear_variante(producto["id"], stock_minimo=3)
    poner_stock(motor, variante["id"], 8)

    respuesta = api.get(f"/api/variantes/{variante['id']}", headers=vendedor)

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "id": variante["id"],
        "sku": "JEAN-32-NEG",
        "producto": {"id": producto["id"], "nombre": "Jean slim", "activo": True},
        "categoria": producto["categoria"],
        "talla": "32",
        "color": "negro",
        "stock": 8,
        "stock_minimo": 3,
        "precio_venta": "45.50",
    }


# ---------- Listado ----------


@pytest.fixture
def surtido(crear_producto, crear_variante, crear_categoria, motor):
    """Tres variantes: JEAN-S (stock 0), JEAN-M (stock 2, mínimo 3), CAM-M (stock 9, mínimo 3)."""
    jeans = crear_categoria("Jeans")
    camisas = crear_categoria("Camisas")
    jean = crear_producto("Jean slim", categoria_id=jeans["id"])
    camisa = crear_producto("Camisa lino", categoria_id=camisas["id"])
    sin_stock = crear_variante(jean["id"], sku="JEAN-S", talla="S", stock_minimo=3)
    bajo = crear_variante(jean["id"], sku="JEAN-M", talla="M", stock_minimo=3)
    alto = crear_variante(camisa["id"], sku="CAM-M", talla="M", stock_minimo=3)
    poner_stock(motor, bajo["id"], 2)
    poner_stock(motor, alto["id"], 9)
    return {
        "jeans": jeans,
        "jean": jean,
        "camisa": camisa,
        "ids": (sin_stock["id"], bajo["id"], alto["id"]),
    }


def skus(api, cabecera, consulta=""):
    return [
        v["sku"] for v in api.get(f"/api/variantes{consulta}", headers=cabecera).json()["items"]
    ]


def test_listado_ordenado_por_sku_con_total(api, admin, surtido):
    respuesta = api.get("/api/variantes", headers=admin).json()
    assert [v["sku"] for v in respuesta["items"]] == ["CAM-M", "JEAN-M", "JEAN-S"]
    assert respuesta["total"] == 3


@pytest.mark.parametrize(
    ("consulta", "esperado"),
    [
        ("?q=jean", ["JEAN-M", "JEAN-S"]),  # por SKU y por nombre del producto
        ("?q=LINO", ["CAM-M"]),  # nombre del producto, sin distinguir mayúsculas
        ("?q=cam-m", ["CAM-M"]),
        ("?q=%25", []),  # % es una letra más
        ("?q=_", []),
        ("?q=%5C", []),
        ("?con_stock=true", ["CAM-M", "JEAN-M"]),
        ("?con_stock=false", ["JEAN-S"]),
        ("?stock_bajo=true", ["JEAN-M", "JEAN-S"]),
        ("?stock_bajo=false", ["CAM-M"]),
        ("?con_stock=true&stock_bajo=true", ["JEAN-M"]),
        ("?q=jean&stock_bajo=false", []),
    ],
)
def test_filtros_de_variantes_para_el_administrador(api, admin, surtido, consulta, esperado):
    assert skus(api, admin, consulta) == esperado


def test_filtros_por_producto_y_categoria(api, admin, surtido):
    assert skus(api, admin, f"?producto_id={surtido['camisa']['id']}") == ["CAM-M"]
    assert skus(api, admin, f"?categoria_id={surtido['jeans']['id']}") == ["JEAN-M", "JEAN-S"]
    assert skus(api, admin, "?producto_id=999") == []


def test_total_y_paginas_con_filtros(api, admin, surtido):
    respuesta = api.get("/api/variantes?stock_bajo=true&tamano=1&pagina=2", headers=admin).json()
    assert [v["sku"] for v in respuesta["items"]] == ["JEAN-S"]
    assert respuesta["total"] == 2


@pytest.mark.parametrize("valor", ["true", "false"])
def test_el_vendedor_recibe_403_si_usa_stock_bajo_con_cualquier_valor(
    api, vendedor, surtido, valor
):
    respuesta = api.get(f"/api/variantes?stock_bajo={valor}", headers=vendedor)
    assert respuesta.status_code == 403
    assert codigo(respuesta) == "PERMISO_DENEGADO"


def test_el_vendedor_puede_filtrar_por_q_y_con_stock(api, vendedor, surtido):
    assert skus(api, vendedor, "?q=jean&con_stock=true") == ["JEAN-M"]


@pytest.mark.parametrize(
    "consulta",
    [
        "q=%00",
        "q=" + "x" * 151,
        "tamano=101",
        "tamano=0",
        "pagina=0",
        f"pagina={10**30}",
        "producto_id=0",
        f"producto_id={2**31}",
        f"categoria_id={10**30}",
        "con_stock=quizas",
        "stock_bajo=quizas",
    ],
)
def test_parametros_invalidos_dan_422(api, admin, vendedor, surtido, consulta):
    for cabecera in (admin, vendedor):
        respuesta = api.get(f"/api/variantes?{consulta}", headers=cabecera)
        assert respuesta.status_code == 422, consulta


def test_listar_variantes_no_hace_una_consulta_por_fila(
    api, admin, motor, crear_producto, crear_variante, crear_categoria
):
    primero = crear_producto("P0", categoria_id=crear_categoria("C0")["id"])
    crear_variante(primero["id"], sku="S0")
    listar = lambda: api.get("/api/variantes", headers=admin)  # noqa: E731
    con_una = contar_selects(motor, listar)

    for n in range(1, 6):
        producto = crear_producto(f"P{n}", categoria_id=crear_categoria(f"C{n}")["id"])
        crear_variante(producto["id"], sku=f"S{n}")

    assert contar_selects(motor, listar) == con_una
