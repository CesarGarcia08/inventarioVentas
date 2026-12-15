"""Productos: alta, edición, precios, desactivación, visibilidad del costo y listados."""

import threading

import pytest
from sqlalchemy import event, text

from app.services import alertas

# ---------- Alta y validación ----------


def test_crear_producto_devuelve_el_objeto_del_administrador(api, admin, crear_categoria):
    categoria = crear_categoria("Jeans")

    respuesta = api.post(
        "/api/productos",
        json={
            "nombre": "  Jean slim ",
            "categoria_id": categoria["id"],
            "precio_costo": "22",
            "precio_venta": "45.5",
        },
        headers=admin,
    )

    assert respuesta.status_code == 201
    assert respuesta.json() == {
        "id": 1,
        "nombre": "Jean slim",
        "descripcion": None,
        "categoria": {"id": categoria["id"], "nombre": "Jeans"},
        "precio_venta": "45.50",
        "precio_costo": "22.00",
        "activo": True,
    }


def test_descripcion_en_blanco_se_guarda_como_nula(crear_producto):
    assert crear_producto(descripcion="   ")["descripcion"] is None
    assert crear_producto(descripcion="  Corte recto ")["descripcion"] == "Corte recto"


def test_ca_m2_05_precio_de_venta_menor_al_costo_da_422(api, admin, crear_categoria):
    categoria = crear_categoria()
    cuerpo = {"nombre": "X", "categoria_id": categoria["id"]}

    respuesta = api.post(
        "/api/productos",
        json={**cuerpo, "precio_costo": "10.00", "precio_venta": "9.99"},
        headers=admin,
    )

    assert respuesta.status_code == 422
    error = respuesta.json()["error"]
    assert error["codigo"] == "VALIDACION_FALLIDA"
    assert [d["campo"] for d in error["detalle"]] == ["precio_venta"]
    # Costo igual al precio de venta sí es válido (RN-06), y costo 0 también.
    for costo, venta in [("10.00", "10.00"), ("0", "0.01")]:
        ok = api.post(
            "/api/productos",
            json={**cuerpo, "precio_costo": costo, "precio_venta": venta},
            headers=admin,
        )
        assert ok.status_code == 201


@pytest.mark.parametrize(
    "valor",
    [
        "45.505",  # más de 2 decimales
        "NaN",
        "Infinity",
        "-Infinity",
        "-1",
        "1e3",
        "0x10",
        "4,50",
        ".5",
        "45.",
        "",
        "  ",
        "abc",
        "10000000000",  # no cabe en NUMERIC(12,2)
        "99999999999.99",
        "1" * 400,
        45.5,  # números JSON: el dinero viaja como texto
        45,
        True,
        None,
        ["45.50"],
    ],
)
def test_dinero_invalido_da_422_en_costo_y_en_venta(api, admin, crear_categoria, valor):
    categoria = crear_categoria()
    for campo, otro in [("precio_venta", "precio_costo"), ("precio_costo", "precio_venta")]:
        cuerpo = {"nombre": "X", "categoria_id": categoria["id"], otro: "0.50", campo: valor}
        if campo == "precio_costo":
            cuerpo["precio_venta"] = "99.00"
        respuesta = api.post("/api/productos", json=cuerpo, headers=admin)
        assert respuesta.status_code == 422, (campo, valor)
        assert respuesta.json()["error"]["codigo"] == "VALIDACION_FALLIDA"


def test_precio_de_venta_cero_da_422_y_el_maximo_de_la_columna_se_acepta(
    api, admin, crear_categoria
):
    categoria = crear_categoria()
    base = {"nombre": "X", "categoria_id": categoria["id"], "precio_costo": "0"}

    assert (
        api.post("/api/productos", json={**base, "precio_venta": "0.00"}, headers=admin).status_code
        == 422
    )
    maximo = api.post(
        "/api/productos", json={**base, "precio_venta": "9999999999.99"}, headers=admin
    )
    assert maximo.status_code == 201
    assert maximo.json()["precio_venta"] == "9999999999.99"


@pytest.mark.parametrize(
    "cambio",
    [
        {"nombre": "   "},
        {"nombre": ""},
        {"nombre": "x" * 151},
        {"nombre": "a\x00b"},
        {"nombre": None},
        {"nombre": 7},
        {"descripcion": "x" * 2001},
        {"descripcion": "a\x00b"},
        {"descripcion": 7},
        {"categoria_id": 0},
        {"categoria_id": 2**31},
        {"categoria_id": "1"},
        {"categoria_id": 1.0},
        {"categoria_id": True},
        {"categoria_id": None},
        {"activo": True},  # `activo` no se envía al crear
        {"extra": 1},
    ],
)
def test_crear_producto_con_datos_invalidos_da_422(api, admin, crear_categoria, cambio):
    categoria = crear_categoria()
    cuerpo = {
        "nombre": "X",
        "categoria_id": categoria["id"],
        "precio_costo": "1.00",
        "precio_venta": "2.00",
        **cambio,
    }
    respuesta = api.post("/api/productos", json=cuerpo, headers=admin)
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["codigo"] == "VALIDACION_FALLIDA"


def test_nombre_y_descripcion_en_el_limite_se_aceptan(api, admin, crear_categoria):
    categoria = crear_categoria()
    respuesta = api.post(
        "/api/productos",
        json={
            "nombre": "n" * 150,
            "descripcion": "d" * 2000,
            "categoria_id": categoria["id"],
            "precio_costo": "1",
            "precio_venta": "2",
        },
        headers=admin,
    )
    assert respuesta.status_code == 201


def test_faltan_campos_obligatorios(api, admin):
    respuesta = api.post("/api/productos", json={}, headers=admin)
    campos = {d["campo"] for d in respuesta.json()["error"]["detalle"]}
    assert respuesta.status_code == 422
    assert campos == {"nombre", "categoria_id", "precio_costo", "precio_venta"}


def test_el_error_de_precio_no_repite_lo_enviado(api, admin, crear_categoria):
    categoria = crear_categoria()
    respuesta = api.post(
        "/api/productos",
        json={
            "nombre": "X",
            "categoria_id": categoria["id"],
            "precio_costo": "1.00",
            "precio_venta": "9876.54321",
        },
        headers=admin,
    )
    assert respuesta.status_code == 422
    assert "9876" not in respuesta.text


def test_categoria_inexistente_da_404_con_detalle_al_crear_y_al_editar(api, admin, crear_producto):
    cuerpo = {"nombre": "X", "categoria_id": 999, "precio_costo": "1", "precio_venta": "2"}
    creado = api.post("/api/productos", json=cuerpo, headers=admin)
    producto = crear_producto()
    editado = api.patch(
        f"/api/productos/{producto['id']}", json={"categoria_id": 999}, headers=admin
    )

    for respuesta in (creado, editado):
        assert respuesta.status_code == 404
        assert respuesta.json()["error"]["detalle"] == {"recurso": "categoria", "id": 999}


# ---------- Edición ----------


def _fila(motor, producto_id):
    with motor.connect() as conexion:
        return conexion.execute(
            text(
                "SELECT nombre, descripcion, precio_costo, activo, creado_en, actualizado_en "
                "FROM productos WHERE id = :id"
            ),
            {"id": producto_id},
        ).one()


def test_patch_cambia_solo_lo_enviado_y_actualiza_actualizado_en(api, admin, motor, crear_producto):
    producto = crear_producto(descripcion="Original")
    antes = _fila(motor, producto["id"])

    respuesta = api.patch(
        f"/api/productos/{producto['id']}", json={"precio_venta": "50"}, headers=admin
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == {**producto, "precio_venta": "50.00"}
    despues = _fila(motor, producto["id"])
    assert despues.nombre == antes.nombre and despues.descripcion == "Original"
    assert despues.creado_en == antes.creado_en
    assert despues.actualizado_en > antes.actualizado_en


def test_patch_con_descripcion_nula_la_borra(api, admin, crear_producto):
    producto = crear_producto(descripcion="Original")
    respuesta = api.patch(
        f"/api/productos/{producto['id']}", json={"descripcion": None}, headers=admin
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["descripcion"] is None


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"nombre": None},
        {"categoria_id": None},
        {"precio_costo": None},
        {"precio_venta": None},
        {"activo": None},
        {"activo": "false"},
        {"activo": 0},
        {"precio_venta": 50},
        {"nombre": " "},
        {},  # un cuerpo vacío no cambia nada: se rechaza
    ],
)
def test_patch_con_null_en_campo_obligatorio_o_cuerpo_vacio_da_422(
    api, admin, motor, crear_producto, cuerpo
):
    producto = crear_producto()
    antes = _fila(motor, producto["id"])

    respuesta = api.patch(f"/api/productos/{producto['id']}", json=cuerpo, headers=admin)

    assert respuesta.status_code == 422
    assert _fila(motor, producto["id"]) == antes


def test_el_cuerpo_vacio_explica_el_problema(api, admin, crear_producto):
    producto = crear_producto()
    respuesta = api.patch(f"/api/productos/{producto['id']}", json={}, headers=admin)
    assert respuesta.json()["error"]["detalle"] == [
        {"campo": "body", "problema": "Envía al menos un campo para modificar."}
    ]


@pytest.mark.parametrize(
    ("cuerpo", "campo"),
    [
        ({"precio_venta": "21.99"}, "precio_venta"),  # menor que el costo guardado (22.00)
        ({"precio_costo": "45.51"}, "precio_venta"),  # mayor que la venta guardada (45.50)
        ({"precio_costo": "30", "precio_venta": "29.99"}, "precio_venta"),
    ],
)
def test_patch_valida_el_precio_contra_el_resultado_final(
    api, admin, crear_producto, cuerpo, campo
):
    producto = crear_producto(costo="22.00", venta="45.50")

    respuesta = api.patch(f"/api/productos/{producto['id']}", json=cuerpo, headers=admin)

    assert respuesta.status_code == 422
    error = respuesta.json()["error"]
    assert error["codigo"] == "VALIDACION_FALLIDA"
    assert error["detalle"][0]["campo"] == campo
    assert (
        api.get(f"/api/productos/{producto['id']}", headers=admin).json()["precio_costo"] == "22.00"
    )


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"precio_venta": "22.00"},
        {"precio_costo": "45.50"},
        {"precio_costo": "10", "precio_venta": "10"},
    ],
)
def test_patch_acepta_precios_que_juntos_son_validos(api, admin, crear_producto, cuerpo):
    producto = crear_producto(costo="22.00", venta="45.50")
    respuesta = api.patch(f"/api/productos/{producto['id']}", json=cuerpo, headers=admin)
    assert respuesta.status_code == 200


def test_patch_cambia_de_categoria_y_nombre(api, admin, crear_producto, crear_categoria):
    producto = crear_producto()
    camisas = crear_categoria("Camisas")

    respuesta = api.patch(
        f"/api/productos/{producto['id']}",
        json={"nombre": "Camisa", "categoria_id": camisas["id"]},
        headers=admin,
    )

    assert respuesta.json()["categoria"] == camisas
    assert respuesta.json()["nombre"] == "Camisa"


@pytest.mark.parametrize("id_", [999, 0, -3, 2**31, 10**30])
def test_producto_inexistente_o_fuera_de_rango_da_404(api, admin, id_):
    for metodo, cuerpo in [("get", None), ("patch", {"activo": False})]:
        respuesta = api.request(metodo, f"/api/productos/{id_}", json=cuerpo, headers=admin)
        assert respuesta.status_code == 404
        assert respuesta.json()["error"]["detalle"] == {"recurso": "producto", "id": id_}


def test_id_de_producto_que_no_es_numero_da_422(api, admin):
    assert api.get("/api/productos/abc", headers=admin).status_code == 422


# ---------- CA-M2-03 (parte de #4): desactivar ----------


def test_ca_m2_03_producto_desactivado_se_oculta_al_vendedor_y_conserva_sus_datos(
    api, admin, vendedor, crear_producto, crear_variante
):
    producto = crear_producto()
    variante = crear_variante(producto["id"])
    otro = crear_producto("Camisa")
    pid, vid = producto["id"], variante["id"]

    desactivado = api.patch(f"/api/productos/{pid}", json={"activo": False}, headers=admin)
    assert desactivado.status_code == 200 and desactivado.json()["activo"] is False

    # El vendedor no lo ve: ni en listas ni por id, ni sus variantes (igual que un id inexistente).
    lista = api.get("/api/productos", headers=vendedor).json()
    assert [p["id"] for p in lista["items"]] == [otro["id"]] and lista["total"] == 1
    assert api.get(f"/api/productos/{pid}", headers=vendedor).status_code == 404
    assert api.get(f"/api/variantes/{vid}", headers=vendedor).status_code == 404
    assert api.get("/api/variantes", headers=vendedor).json() == {
        "items": [],
        "total": 0,
        "pagina": 1,
        "tamano": 20,
    }
    assert api.get(f"/api/variantes?producto_id={pid}", headers=vendedor).json()["total"] == 0
    inexistente = api.get("/api/productos/999", headers=vendedor)
    assert (
        api.get(f"/api/productos/{pid}", headers=vendedor).json()["error"]["mensaje"]
        == (inexistente.json()["error"]["mensaje"])
    )

    # El administrador lo sigue viendo, con sus variantes y todos sus datos.
    assert api.get(f"/api/productos/{pid}", headers=admin).json()["variantes"][0]["id"] == vid
    assert api.get(f"/api/variantes/{vid}", headers=admin).json()["producto"]["activo"] is False
    assert api.get("/api/productos?activo=false", headers=admin).json()["total"] == 1
    assert api.get("/api/variantes", headers=admin).json()["total"] == 1

    # Reactivarlo lo devuelve al vendedor.
    api.patch(f"/api/productos/{pid}", json={"activo": True}, headers=admin)
    assert api.get(f"/api/productos/{pid}", headers=vendedor).status_code == 200


@pytest.mark.parametrize("valor", ["false", "true", "banana"])
def test_el_filtro_activo_lo_ignora_el_vendedor(api, vendedor, admin, crear_producto, valor):
    activo = crear_producto("Activo")
    inactivo = crear_producto("Inactivo")
    api.patch(f"/api/productos/{inactivo['id']}", json={"activo": False}, headers=admin)

    respuesta = api.get(f"/api/productos?activo={valor}", headers=vendedor)

    if valor == "banana":  # un valor que no es booleano sigue siendo un error de validación
        assert respuesta.status_code == 422
    else:
        assert [p["id"] for p in respuesta.json()["items"]] == [activo["id"]]


# ---------- CA-M2-06 / RN-09: el vendedor nunca recibe el costo ----------


def test_ca_m2_06_el_vendedor_no_recibe_precio_costo_en_ninguna_respuesta(
    api, admin, vendedor, crear_producto, crear_variante
):
    producto = crear_producto(costo="22.00", venta="45.50")
    variante = crear_variante(producto["id"])
    pid, vid = producto["id"], variante["id"]

    respuestas = [
        api.get("/api/productos", headers=vendedor),
        api.get(
            f"/api/productos?q=jean&categoria_id={producto['categoria']['id']}", headers=vendedor
        ),
        api.get(f"/api/productos/{pid}", headers=vendedor),
        api.get("/api/variantes", headers=vendedor),
        api.get(f"/api/variantes/{vid}", headers=vendedor),
        api.get("/api/productos/999", headers=vendedor),
        api.get("/api/productos?pagina=0", headers=vendedor),
        api.post("/api/productos", json={}, headers=vendedor),
        api.patch(f"/api/productos/{pid}", json={"precio_costo": "1"}, headers=vendedor),
    ]

    for respuesta in respuestas:
        assert "precio_costo" not in respuesta.text, respuesta.request.url
        assert "22.00" not in respuesta.text
    detalle = respuestas[2].json()
    assert detalle["precio_venta"] == "45.50"
    assert detalle["variantes"][0]["precio_venta"] == "45.50"
    assert respuestas[4].json()["stock"] == 0


def test_el_administrador_recibe_precio_costo_tambien_en_las_variantes_anidadas(
    api, admin, crear_producto, crear_variante
):
    producto = crear_producto(costo="22.00", venta="45.50")
    variante = crear_variante(producto["id"])

    detalle = api.get(f"/api/productos/{producto['id']}", headers=admin).json()
    lista = api.get("/api/productos", headers=admin).json()["items"][0]

    assert detalle["precio_costo"] == "22.00"
    assert detalle["variantes"][0]["precio_costo"] == "22.00"
    assert lista["precio_costo"] == "22.00"
    assert variante["precio_costo"] == "22.00"


def test_el_vendedor_no_puede_deducir_el_costo_con_parametros(api, vendedor, crear_producto):
    crear_producto("Caro", costo="30.00", venta="31.00")
    crear_producto("Barato", costo="1.00", venta="2.00")
    # No existen filtros ni orden por costo: esos parámetros no cambian el resultado.
    base = api.get("/api/productos", headers=vendedor).json()
    for parametro in ["precio_costo=30.00", "precio_costo_max=5", "orden=precio_costo"]:
        assert api.get(f"/api/productos?{parametro}", headers=vendedor).json() == base


def test_el_vendedor_no_puede_crear_ni_editar_productos(api, vendedor, crear_producto):
    producto = crear_producto()
    assert api.post("/api/productos", json={}, headers=vendedor).status_code == 403
    assert (
        api.patch(f"/api/productos/{producto['id']}", json={}, headers=vendedor).status_code == 403
    )
    assert (
        api.post(
            f"/api/productos/{producto['id']}/variantes", json={}, headers=vendedor
        ).status_code
        == 403
    )


def test_los_productos_exigen_sesion(api, crear_producto):
    producto = crear_producto()
    assert api.get("/api/productos").status_code == 401
    assert api.get(f"/api/productos/{producto['id']}").status_code == 401


# ---------- Listado: filtros, paginación y orden ----------


def test_filtro_q_busca_por_nombre_sin_distinguir_mayusculas(api, admin, crear_producto):
    crear_producto("Jean slim")
    crear_producto("Camisa")

    respuesta = api.get("/api/productos?q=JEAN", headers=admin).json()

    assert [p["nombre"] for p in respuesta["items"]] == ["Jean slim"]
    assert respuesta["total"] == 1


@pytest.mark.parametrize(
    ("busqueda", "esperado"),
    [
        ("%25", ["100% algodon"]),  # %
        ("_", ["Talla_unica"]),
        ("%5C", ["Ruta\\corta"]),  # \
        ("a%25", []),  # no es un comodín
        ("100%25 a", ["100% algodon"]),
        ("   ", ["100% algodon", "Camisa", "Ruta\\corta", "Talla_unica"]),  # en blanco: sin filtro
    ],
)
def test_q_trata_porcentaje_guion_bajo_y_barra_como_letras(
    api, admin, crear_producto, crear_categoria, busqueda, esperado
):
    categoria = crear_categoria()
    for nombre in ["100% algodon", "Camisa", "Talla_unica", "Ruta\\corta"]:
        crear_producto(nombre, categoria_id=categoria["id"])

    respuesta = api.get(f"/api/productos?q={busqueda}", headers=admin).json()

    assert [p["nombre"] for p in respuesta["items"]] == esperado


@pytest.mark.parametrize("q", ["%00", "a%00b", "x" * 151])
def test_q_invalido_da_422(api, admin, vendedor, q):
    for cabecera in (admin, vendedor):
        respuesta = api.get(f"/api/productos?q={q}", headers=cabecera)
        assert respuesta.status_code == 422
        assert respuesta.json()["error"]["codigo"] == "VALIDACION_FALLIDA"


def test_filtro_por_categoria_y_total_con_filtros(api, admin, crear_producto, crear_categoria):
    jeans = crear_categoria("Jeans")
    camisas = crear_categoria("Camisas")
    crear_producto("Jean A", categoria_id=jeans["id"])
    crear_producto("Jean B", categoria_id=jeans["id"])
    crear_producto("Camisa A", categoria_id=camisas["id"])

    respuesta = api.get(
        f"/api/productos?categoria_id={jeans['id']}&q=jean&tamano=1&pagina=2", headers=admin
    ).json()

    assert respuesta["total"] == 2  # el total ignora la página
    assert [p["nombre"] for p in respuesta["items"]] == ["Jean B"]
    assert (respuesta["pagina"], respuesta["tamano"]) == (2, 1)


def test_filtro_activo_para_el_administrador(api, admin, crear_producto):
    crear_producto("Activo")
    inactivo = crear_producto("Inactivo")
    api.patch(f"/api/productos/{inactivo['id']}", json={"activo": False}, headers=admin)

    def nombres(consulta):
        return [
            p["nombre"] for p in api.get(f"/api/productos{consulta}", headers=admin).json()["items"]
        ]

    assert nombres("") == ["Activo", "Inactivo"]
    assert nombres("?activo=true") == ["Activo"]
    assert nombres("?activo=false") == ["Inactivo"]


def test_la_paginacion_recorre_todo_con_orden_estable_aunque_los_nombres_se_repitan(
    api, admin, crear_producto, crear_categoria
):
    categoria = crear_categoria()
    ids = [crear_producto("Igual", categoria_id=categoria["id"])["id"] for _ in range(5)]

    paginas = [
        api.get(f"/api/productos?tamano=2&pagina={n}", headers=admin).json()["items"]
        for n in (1, 2, 3, 4)
    ]

    assert [[p["id"] for p in pagina] for pagina in paginas] == [ids[0:2], ids[2:4], ids[4:5], []]


def test_el_tamano_por_defecto_es_20_y_el_maximo_100(api, admin, crear_producto):
    crear_producto()
    assert api.get("/api/productos", headers=admin).json()["tamano"] == 20
    assert api.get("/api/productos?tamano=100", headers=admin).status_code == 200


@pytest.mark.parametrize(
    "consulta",
    [
        "tamano=101",
        "tamano=0",
        "tamano=-1",
        "tamano=abc",
        "pagina=0",
        "pagina=-1",
        "pagina=1000001",
        f"pagina={10**30}",
        "categoria_id=0",
        f"categoria_id={2**31}",
        f"categoria_id={10**30}",
        "categoria_id=abc",
        "activo=quizas",
    ],
)
def test_parametros_invalidos_dan_422_y_nunca_500(api, admin, crear_producto, consulta):
    crear_producto()
    respuesta = api.get(f"/api/productos?{consulta}", headers=admin)
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["codigo"] == "VALIDACION_FALLIDA"


def test_pagina_grande_pero_valida_devuelve_lista_vacia_con_el_total(api, admin, crear_producto):
    crear_producto()
    respuesta = api.get("/api/productos?pagina=1000000&tamano=100", headers=admin)
    assert respuesta.status_code == 200
    assert respuesta.json()["items"] == [] and respuesta.json()["total"] == 1


def test_categoria_inexistente_como_filtro_da_lista_vacia(api, admin, crear_producto):
    crear_producto()
    respuesta = api.get("/api/productos?categoria_id=999", headers=admin)
    assert respuesta.json()["total"] == 0


# ---------- Consultas a la base ----------


def contar_selects(motor, accion):
    """Cuántos SELECT corre `accion()` contra la base."""
    consultas = []
    alertas.esperar_envios()  # los envíos de alertas anteriores no deben mezclarse con la cuenta

    def registrar(conexion, cursor, sentencia, *resto):
        # El hilo que envía el webhook (RN-23) corre aparte de la solicitud: no cuenta.
        if threading.current_thread().name.startswith("alertas-n8n"):
            return
        if sentencia.lstrip().upper().startswith("SELECT"):
            consultas.append(sentencia)

    event.listen(motor, "before_cursor_execute", registrar)
    try:
        accion()
    finally:
        event.remove(motor, "before_cursor_execute", registrar)
    return len(consultas)


def test_listar_y_detallar_productos_no_hace_una_consulta_por_fila(
    api, admin, motor, crear_producto, crear_variante, crear_categoria
):
    categoria = crear_categoria()
    primero = crear_producto("P0", categoria_id=categoria["id"])
    crear_variante(primero["id"], sku="S0")
    listar = lambda: api.get("/api/productos", headers=admin)  # noqa: E731
    detallar = lambda: api.get(f"/api/productos/{primero['id']}", headers=admin)  # noqa: E731
    con_uno = (contar_selects(motor, listar), contar_selects(motor, detallar))

    for n in range(1, 6):
        otra = crear_categoria(f"Cat {n}")
        producto = crear_producto(f"P{n}", categoria_id=otra["id"])
        crear_variante(producto["id"], sku=f"S{n}")
        crear_variante(primero["id"], sku=f"T{n}", talla=f"T{n}")

    assert (contar_selects(motor, listar), contar_selects(motor, detallar)) == con_uno
