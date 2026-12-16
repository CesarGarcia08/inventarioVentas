"""Gestión de vendedores y perfil del administrador (issue #48): CA-M1-08 a CA-M1-13."""

import pytest
from sqlalchemy import text

from tests.conftest import PASSWORD_PRUEBA

RUTA = "/api/vendedores"
YO = "/api/auth/yo"
NUEVO = {"nombre": " Luis Mora ", "email": " Luis@Percha.test ", "password": "clave-larga-1"}


def codigo(respuesta):
    return respuesta.json()["error"]["codigo"]


def campos(respuesta):
    return [problema["campo"] for problema in respuesta.json()["error"]["detalle"]]


def crear(api, admin, **cambios):
    respuesta = api.post(RUTA, json=NUEVO | cambios, headers=admin)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def entrar(api, email, password):
    return api.post("/api/auth/login", json={"email": email, "password": password})


# ---------- Vendedores ----------


def test_crear_vendedor_y_que_inicie_sesion(api, admin):
    creado = crear(api, admin)
    assert set(creado) == {"id", "nombre", "email", "activo", "creado_en"}  # sin contraseña
    assert (creado["nombre"], creado["email"], creado["activo"]) == (
        "Luis Mora",
        "luis@percha.test",
        True,
    )
    sesion = entrar(api, "luis@percha.test", "clave-larga-1")
    assert sesion.status_code == 200 and sesion.json()["usuario"]["rol"] == "vendedor"


def test_listar_solo_vendedores_con_filtro_y_orden(api, admin):
    crear(api, admin, nombre="Zoe", email="z@x.com")
    inactivo = crear(api, admin, nombre="ana", email="a@x.com")
    api.patch(f"{RUTA}/{inactivo['id']}", json={"activo": False}, headers=admin)
    todos = api.get(RUTA, headers=admin).json()
    assert todos["total"] == 2 and [v["nombre"] for v in todos["items"]] == ["ana", "Zoe"]
    activos = api.get(f"{RUTA}?activo=true", headers=admin).json()
    assert [v["nombre"] for v in activos["items"]] == ["Zoe"]


def test_editar_desactivar_y_reactivar(api, admin):
    id = crear(api, admin)["id"]
    cambios = {"nombre": "Luis M.", "email": "LM@x.com", "password": "otra-clave-2"}
    editado = api.patch(f"{RUTA}/{id}", json=cambios, headers=admin)
    assert editado.status_code == 200
    assert (editado.json()["nombre"], editado.json()["email"]) == ("Luis M.", "lm@x.com")
    assert entrar(api, "lm@x.com", "clave-larga-1").status_code == 401  # la anterior ya no sirve
    token = entrar(api, "lm@x.com", "otra-clave-2").json()["access_token"]
    cabecera = {"Authorization": f"Bearer {token}"}

    api.patch(f"{RUTA}/{id}", json={"activo": False}, headers=admin)
    assert codigo(api.get(YO, headers=cabecera)) == "USUARIO_INACTIVO"  # también la sesión abierta
    api.patch(f"{RUTA}/{id}", json={"activo": True}, headers=admin)
    assert api.get(YO, headers=cabecera).status_code == 200


def test_correo_repetido_sin_distinguir_mayusculas(api, admin):
    crear(api, admin)
    otro = crear(api, admin, email="otro@x.com")
    assert api.post(RUTA, json=NUEVO | {"email": "ADMIN@x.com"}, headers=admin).status_code == 409
    repetido = api.patch(f"{RUTA}/{otro['id']}", json={"email": "LUIS@percha.test"}, headers=admin)
    assert repetido.status_code == 409 and codigo(repetido) == "EMAIL_DUPLICADO"


def test_eliminar_sin_historial_si_y_con_historial_no(api, admin, motor):
    libre, con_historial = crear(api, admin), crear(api, admin, email="b@x.com")
    with motor.begin() as conexion:
        conexion.execute(
            text(
                "INSERT INTO promociones (nombre, descuento_pct, fecha_inicio, fecha_fin, "
                "creado_por) VALUES ('X', 10, '2026-12-01', '2026-12-31', :id)"
            ),
            {"id": con_historial["id"]},
        )
    assert api.delete(f"{RUTA}/{libre['id']}", headers=admin).status_code == 204
    assert api.get(f"{RUTA}/{libre['id']}", headers=admin).status_code == 404
    negado = api.delete(f"{RUTA}/{con_historial['id']}", headers=admin)
    assert negado.status_code == 409 and codigo(negado) == "USUARIO_CON_HISTORIAL"
    assert api.get(f"{RUTA}/{con_historial['id']}", headers=admin).status_code == 200


@pytest.mark.parametrize("metodo", ["get", "patch", "delete"])
def test_un_administrador_no_se_gestiona_aqui(api, admin, nuevo_usuario, metodo):
    otro = nuevo_usuario("jefe@x.com", "administrador", "Jefe")
    extra = {"json": {"activo": False}} if metodo == "patch" else {}
    for id in (otro.id, 0, 99_999_999_999):
        respuesta = getattr(api, metodo)(f"{RUTA}/{id}", headers=admin, **extra)
        assert respuesta.status_code == 404, respuesta.text


@pytest.mark.parametrize(
    ("cambio", "campo"),
    [
        ({"nombre": "  "}, "nombre"),
        ({"nombre": "x" * 101}, "nombre"),
        ({"email": "sin-arroba"}, "email"),
        ({"email": "a b@x.com"}, "email"),
        ({"password": "corta"}, "password"),
        ({"password": "x" * 257}, "password"),
        ({"rol": "administrador"}, "rol"),
    ],
)
def test_datos_invalidos_dan_422_sin_repetir_la_contrasena(api, admin, cambio, campo):
    respuesta = api.post(RUTA, json=NUEVO | cambio, headers=admin)
    assert respuesta.status_code == 422 and campos(respuesta) == [campo]
    assert (NUEVO | cambio)["password"] not in respuesta.text


def test_el_vendedor_no_entra_y_sin_sesion_tampoco(api, vendedor):
    llamadas = [
        ("get", RUTA, None), ("post", RUTA, NUEVO), ("get", f"{RUTA}/1", None),
        ("patch", f"{RUTA}/1", {"nombre": "X"}), ("delete", f"{RUTA}/1", None),
        ("patch", YO, {"nombre": "X"}),
    ]  # fmt: skip
    for metodo, ruta, cuerpo in llamadas:
        extra = {"json": cuerpo} if cuerpo else {}
        assert getattr(api, metodo)(ruta, headers=vendedor, **extra).status_code == 403
        assert getattr(api, metodo)(ruta, **extra).status_code == 401


def test_editar_rechaza_rol_nulos_y_cuerpo_vacio(api, admin):
    id = crear(api, admin)["id"]
    for cuerpo in ({"rol": "administrador"}, {"nombre": None}, {"password": None}, {}):
        assert api.patch(f"{RUTA}/{id}", json=cuerpo, headers=admin).status_code == 422


def test_la_lista_se_pagina(api, admin):
    for i in range(3):
        crear(api, admin, nombre=f"V{i}", email=f"v{i}@x.com")
    hoja = api.get(f"{RUTA}?pagina=2&tamano=2", headers=admin).json()
    assert hoja["total"] == 3 and [v["nombre"] for v in hoja["items"]] == ["V2"]


def test_un_correo_que_crece_en_minusculas_da_422(api, admin):
    largo = "\u0130" * 250 + "@x.co"
    assert api.post(RUTA, json=NUEVO | {"email": largo}, headers=admin).status_code == 422


# ---------- Perfil del administrador ----------


def test_el_perfil_no_repite_las_contrasenas_rechazadas(api, admin):
    for cuerpo in ({"password_nueva": "corta"}, {"nombre": "A", "password_actual": "z" * 257}):
        respuesta = api.patch(YO, json=cuerpo, headers=admin)
        assert respuesta.status_code == 422
        assert "corta" not in respuesta.text and "zzz" not in respuesta.text


def test_cambiar_el_nombre_no_pide_contrasena(api, admin):
    respuesta = api.patch(YO, json={"nombre": " César García "}, headers=admin)
    assert respuesta.status_code == 200 and respuesta.json()["nombre"] == "César García"
    assert api.get(YO, headers=admin).json()["nombre"] == "César García"
    # El mismo correo, sin cambios, tampoco la pide.
    igual = api.patch(YO, json={"nombre": "César", "email": "ADMIN@x.com"}, headers=admin)
    assert igual.status_code == 200


@pytest.mark.parametrize("cambio", [{"email": "yo@x.com"}, {"password_nueva": "nueva-clave-9"}])
@pytest.mark.parametrize("actual", [{}, {"password_actual": "equivocada"}])
def test_correo_y_contrasena_piden_la_actual(api, admin, cambio, actual):
    respuesta = api.patch(YO, json={"nombre": "No", **cambio, **actual}, headers=admin)
    assert respuesta.status_code == 422 and campos(respuesta) == ["password_actual"]
    assert api.get(YO, headers=admin).json()["nombre"] == "Admin"  # no se guardó nada
    assert entrar(api, "admin@x.com", PASSWORD_PRUEBA).status_code == 200


def test_cambiar_correo_y_contrasena_con_la_actual(api, admin):
    cuerpo = {"email": "Cesar@x.com", "password_nueva": "nueva-clave-9"}
    respuesta = api.patch(YO, json=cuerpo | {"password_actual": PASSWORD_PRUEBA}, headers=admin)
    assert respuesta.status_code == 200, respuesta.text
    assert entrar(api, "cesar@x.com", "nueva-clave-9").status_code == 200
    assert entrar(api, "cesar@x.com", PASSWORD_PRUEBA).status_code == 401


def test_el_perfil_no_cambia_rol_ni_estado_ni_usa_un_correo_ajeno(api, admin, vendedor):
    for prohibido in ({"rol": "vendedor"}, {"activo": False}, {}):
        assert api.patch(YO, json=prohibido, headers=admin).status_code == 422
    ajeno = {"email": "vende@x.com", "password_actual": PASSWORD_PRUEBA}
    assert codigo(api.patch(YO, json=ajeno, headers=admin)) == "EMAIL_DUPLICADO"
