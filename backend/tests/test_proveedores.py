"""Proveedores (issue #6): alta, edición, validación, filtros, paginación y permisos."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.schemas.comun import ID_MAXIMO

RUTA = "/api/proveedores"


def codigo(respuesta):
    return respuesta.json()["error"]["codigo"]


def campos(respuesta):
    return [problema["campo"] for problema in respuesta.json()["error"]["detalle"]]


def crear(api, admin, nombre="Textiles del Istmo", **extra):
    respuesta = api.post(RUTA, json={"nombre": nombre, **extra}, headers=admin)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def listar(api, admin, consulta=""):
    respuesta = api.get(f"{RUTA}{consulta}", headers=admin)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def nombres(cuerpo):
    return [p["nombre"] for p in cuerpo["items"]]


# ---------- Alta ----------


def test_crear_proveedor_con_solo_el_nombre_devuelve_el_objeto_de_api_md(api, admin):
    respuesta = api.post(RUTA, json={"nombre": "Textiles del Istmo"}, headers=admin)

    assert respuesta.status_code == 201
    assert respuesta.json() == {
        "id": 1,
        "nombre": "Textiles del Istmo",
        "contacto": None,
        "telefono": None,
        "email": None,
        "activo": True,
    }


def test_crear_proveedor_completo_recorta_los_textos(api, admin):
    respuesta = api.post(
        RUTA,
        json={
            "nombre": "  Textiles del Istmo ",
            "contacto": " Marta Ríos ",
            "telefono": " 507-555-0101 ",
            "email": " ventas@istmo.test ",
        },
        headers=admin,
    )

    assert respuesta.status_code == 201
    assert respuesta.json() == {
        "id": 1,
        "nombre": "Textiles del Istmo",
        "contacto": "Marta Ríos",
        "telefono": "507-555-0101",
        "email": "ventas@istmo.test",
        "activo": True,
    }


def test_los_datos_opcionales_en_blanco_o_null_se_guardan_como_null(api, admin):
    proveedor = crear(api, admin, contacto="   ", telefono=None, email="\t")

    assert (proveedor["contacto"], proveedor["telefono"], proveedor["email"]) == (None, None, None)


def test_dos_proveedores_pueden_llamarse_igual(api, admin):
    # La spec no pide nombre único (data-model.md): dos sucursales pueden compartirlo.
    crear(api, admin, "Textiles")
    crear(api, admin, "textiles")

    assert listar(api, admin)["total"] == 2


def test_los_limites_de_largo_se_aceptan(api, admin):
    proveedor = crear(api, admin, "n" * 150, contacto="c" * 100, telefono="t" * 30, email="e" * 255)

    assert len(proveedor["nombre"]) == 150
    assert len(proveedor["email"]) == 255


CUERPOS_INVALIDOS = [
    ({}, ["nombre"]),
    ({"nombre": ""}, ["nombre"]),
    ({"nombre": "   "}, ["nombre"]),
    ({"nombre": None}, ["nombre"]),
    ({"nombre": 5}, ["nombre"]),
    ({"nombre": "n" * 151}, ["nombre"]),
    ({"nombre": "a\x00b"}, ["nombre"]),
    ({"nombre": "P", "contacto": "c" * 101}, ["contacto"]),
    ({"nombre": "P", "telefono": "t" * 31}, ["telefono"]),
    ({"nombre": "P", "email": "e" * 256}, ["email"]),
    ({"nombre": "P", "contacto": 7}, ["contacto"]),
    ({"nombre": "P", "email": "a\x00"}, ["email"]),
    ({"nombre": "P", "activo": False}, ["activo"]),  # el alta no recibe `activo`
    ({"nombre": "P", "id": 3}, ["id"]),
    ({"nombre": "P", "extra": 1, "otro": 2}, ["extra", "otro"]),
]


@pytest.mark.parametrize(("cuerpo", "esperados"), CUERPOS_INVALIDOS)
def test_un_alta_invalida_da_422_con_el_campo_y_no_guarda_nada(api, admin, cuerpo, esperados):
    respuesta = api.post(RUTA, json=cuerpo, headers=admin)

    assert respuesta.status_code == 422
    assert codigo(respuesta) == "VALIDACION_FALLIDA"
    assert campos(respuesta) == esperados
    assert listar(api, admin)["total"] == 0


def test_un_nombre_con_sustituto_suelto_da_422(api, admin):
    cuerpo = b'{"nombre": "a\\ud800b"}'

    respuesta = api.post(
        RUTA, content=cuerpo, headers={**admin, "Content-Type": "application/json"}
    )

    assert respuesta.status_code == 422
    assert campos(respuesta) == ["nombre"]


def test_un_422_no_repite_el_valor_enviado(api, admin):
    respuesta = api.post(RUTA, json={"nombre": "P", "email": "x" * 300}, headers=admin)

    assert "xxxx" not in respuesta.text


def test_un_cuerpo_que_no_es_json_da_422(api, admin):
    respuesta = api.post(
        RUTA, content=b"{no es json", headers={**admin, "Content-Type": "application/json"}
    )

    assert respuesta.status_code == 422
    assert codigo(respuesta) == "VALIDACION_FALLIDA"


# ---------- Edición ----------


def test_patch_cambia_solo_lo_enviado(api, admin):
    original = crear(api, admin, contacto="Marta", telefono="123", email="a@b.test")

    respuesta = api.patch(f"{RUTA}/{original['id']}", json={"telefono": " 999 "}, headers=admin)

    assert respuesta.status_code == 200
    assert respuesta.json() == {**original, "telefono": "999"}


def test_patch_desactiva_y_reactiva(api, admin):
    proveedor = crear(api, admin)
    url = f"{RUTA}/{proveedor['id']}"

    assert api.patch(url, json={"activo": False}, headers=admin).json()["activo"] is False
    assert api.patch(url, json={"activo": True}, headers=admin).json()["activo"] is True


def test_patch_con_null_borra_los_datos_de_contacto_pero_no_el_nombre(api, admin):
    proveedor = crear(api, admin, contacto="Marta", telefono="123", email="a@b.test")
    url = f"{RUTA}/{proveedor['id']}"

    borrado = api.patch(
        url, json={"contacto": None, "telefono": "  ", "email": None}, headers=admin
    )
    assert borrado.status_code == 200
    assert (borrado.json()["contacto"], borrado.json()["telefono"]) == (None, None)
    assert borrado.json()["email"] is None
    assert borrado.json()["nombre"] == "Textiles del Istmo"

    for cuerpo in ({"nombre": None}, {"activo": None}):
        respuesta = api.patch(url, json=cuerpo, headers=admin)
        assert respuesta.status_code == 422, cuerpo
        assert campos(respuesta) == list(cuerpo)


@pytest.mark.parametrize(
    ("cuerpo", "esperados"),
    [
        ({}, ["body"]),  # no hay nada que cambiar
        ({"nombre": ""}, ["nombre"]),
        ({"nombre": "n" * 151}, ["nombre"]),
        ({"activo": "true"}, ["activo"]),
        ({"activo": 1}, ["activo"]),
        ({"id": 5}, ["id"]),
        ({"email": "e" * 256}, ["email"]),
        ({"contacto": "a\x00"}, ["contacto"]),
    ],
)
def test_un_patch_invalido_da_422_y_no_cambia_nada(api, admin, cuerpo, esperados):
    proveedor = crear(api, admin)

    respuesta = api.patch(f"{RUTA}/{proveedor['id']}", json=cuerpo, headers=admin)

    assert respuesta.status_code == 422
    assert campos(respuesta) == esperados
    assert listar(api, admin)["items"] == [proveedor]


def test_patch_de_un_proveedor_inexistente_da_404_con_detalle(api, admin):
    for id_ in (999, ID_MAXIMO + 1, 10**30):
        respuesta = api.patch(f"{RUTA}/{id_}", json={"activo": False}, headers=admin)

        assert respuesta.status_code == 404
        assert codigo(respuesta) == "NO_ENCONTRADO"
        assert respuesta.json()["error"]["detalle"] == {"recurso": "proveedor", "id": id_}


def test_patch_con_un_id_que_no_es_numero_da_422(api, admin):
    assert api.patch(f"{RUTA}/abc", json={"activo": False}, headers=admin).status_code == 422


# ---------- Listado ----------


@pytest.fixture
def cuatro(api, admin):
    for nombre in ("beta", "Alfa", "Zeta", "alfa"):
        crear(api, admin, nombre)
    api.patch(f"{RUTA}/3", json={"activo": False}, headers=admin)  # Zeta inactivo


def test_el_listado_ordena_por_nombre_sin_distinguir_mayusculas_y_luego_por_id(api, admin, cuatro):
    cuerpo = listar(api, admin)

    assert nombres(cuerpo) == ["Alfa", "alfa", "beta", "Zeta"]
    assert [p["id"] for p in cuerpo["items"]] == [2, 4, 1, 3]
    assert (cuerpo["total"], cuerpo["pagina"], cuerpo["tamano"]) == (4, 1, 20)


def test_el_filtro_activo(api, admin, cuatro):
    assert nombres(listar(api, admin, "?activo=true")) == ["Alfa", "alfa", "beta"]
    assert nombres(listar(api, admin, "?activo=false")) == ["Zeta"]
    assert listar(api, admin, "?activo=false")["total"] == 1


def test_paginacion(api, admin, cuatro):
    segunda = listar(api, admin, "?tamano=3&pagina=2")
    assert (nombres(segunda), segunda["total"], segunda["pagina"], segunda["tamano"]) == (
        ["Zeta"],
        4,
        2,
        3,
    )
    vacia = listar(api, admin, "?pagina=50")
    assert (vacia["items"], vacia["total"]) == ([], 4)
    assert listar(api, admin, "?tamano=100&pagina=1000000")["items"] == []
    assert listar(api, admin, "?activo=true&tamano=2")["total"] == 3


@pytest.mark.parametrize(
    "consulta",
    ["?pagina=0", "?pagina=1000001", "?tamano=0", "?tamano=101", "?activo=quizas", "?pagina=x"],
)
def test_parametros_invalidos_dan_422(api, admin, consulta):
    assert api.get(f"{RUTA}{consulta}", headers=admin).status_code == 422


# ---------- Permisos (CA-M3-04) ----------


def test_ca_m3_04_el_vendedor_recibe_403_y_no_cambia_nada(api, admin, vendedor):
    proveedor = crear(api, admin)

    pedidos = [
        api.get(RUTA, headers=vendedor),
        api.get(f"{RUTA}?activo=true", headers=vendedor),
        api.post(RUTA, json={"nombre": "Otro"}, headers=vendedor),
        api.patch(f"{RUTA}/{proveedor['id']}", json={"activo": False}, headers=vendedor),
        api.post(RUTA, json={}, headers=vendedor),  # el rol se revisa antes que el cuerpo
        api.patch(f"{RUTA}/999", json={"activo": False}, headers=vendedor),
    ]

    for respuesta in pedidos:
        assert respuesta.status_code == 403
        assert codigo(respuesta) == "PERMISO_DENEGADO"
    assert listar(api, admin)["items"] == [proveedor]


def test_sin_token_da_401(api):
    for respuesta in (
        api.get(RUTA),
        api.post(RUTA, json={"nombre": "P"}),
        api.patch(f"{RUTA}/1", json={"activo": False}),
    ):
        assert respuesta.status_code == 401
        assert codigo(respuesta) == "NO_AUTENTICADO"
        assert respuesta.headers["www-authenticate"] == "Bearer"


def test_no_hay_ruta_para_borrar_ni_para_leer_uno_solo(api, admin):
    proveedor = crear(api, admin)

    assert api.delete(f"{RUTA}/{proveedor['id']}", headers=admin).status_code == 405
    assert api.get(f"{RUTA}/{proveedor['id']}", headers=admin).status_code == 405


# ---------- La base ----------


def test_la_base_rechaza_un_proveedor_sin_nombre_o_con_nombre_demasiado_largo(motor):
    for sql in (
        "INSERT INTO proveedores (nombre) VALUES (NULL)",
        f"INSERT INTO proveedores (nombre) VALUES ('{'x' * 151}')",
        f"INSERT INTO proveedores (nombre, telefono) VALUES ('P', '{'1' * 31}')",
    ):
        with pytest.raises(Exception) as error:  # noqa: PT011 - IntegrityError o DataError
            with motor.begin() as conexion:
                conexion.execute(text(sql))
        assert error.type.__name__ in {"IntegrityError", "DataError"}, sql


def test_la_base_no_deja_borrar_un_proveedor_con_compras(motor):
    with motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO usuarios (nombre, email, password_hash, rol) "
                "VALUES ('A', 'a@x.com', 'h', 'administrador')"
            )
        )
        conexion.execute(text("INSERT INTO proveedores (nombre) VALUES ('P')"))
        conexion.execute(
            text("INSERT INTO compras (proveedor_id, usuario_id, total) VALUES (1, 1, 0)")
        )

    with pytest.raises(IntegrityError), motor.begin() as conexion:
        conexion.execute(text("DELETE FROM proveedores WHERE id = 1"))
