"""Sesión y roles en rutas protegidas (CA-M1-04, 05, 06 y casos de borde)."""

from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import text

from app.config import get_settings
from app.models import Rol


def codigo(respuesta) -> str:
    return respuesta.json()["error"]["codigo"]


def token_con(usuario_id=1, exp=None, clave=None, algoritmo="HS256") -> dict[str, str]:
    datos = {"sub": str(usuario_id), "exp": exp or datetime.now(UTC) + timedelta(minutes=5)}
    token = jwt.encode(datos, clave or get_settings().jwt_secret, algorithm=algoritmo)
    return {"Authorization": f"Bearer {token}"}


def test_ca_m1_04_sin_token(api):
    respuesta = api.get("/api/auth/yo")
    assert respuesta.status_code == 401
    assert codigo(respuesta) == "NO_AUTENTICADO"
    assert respuesta.headers["www-authenticate"] == "Bearer"


def test_ca_m1_04_esquema_distinto_de_bearer(api, nuevo_usuario):
    respuesta = api.get("/api/auth/yo", headers={"Authorization": "Basic YW5hOmNsYXZl"})
    assert respuesta.status_code == 401
    assert codigo(respuesta) == "NO_AUTENTICADO"


def test_ca_m1_04_token_vencido(api, nuevo_usuario):
    usuario = nuevo_usuario()
    ayer = datetime.now(UTC) - timedelta(days=1)
    respuesta = api.get("/api/auth/yo", headers=token_con(usuario.id, exp=ayer))
    assert respuesta.status_code == 401
    assert codigo(respuesta) == "TOKEN_VENCIDO"


def test_ca_m1_04_token_alterado(api, nuevo_usuario, cabecera):
    usuario = nuevo_usuario()
    token = cabecera(usuario)["Authorization"]
    respuesta = api.get("/api/auth/yo", headers={"Authorization": token[:-3] + "abc"})
    assert respuesta.status_code == 401
    assert codigo(respuesta) == "TOKEN_INVALIDO"


def test_token_con_otro_secreto_y_con_alg_none(api, nuevo_usuario):
    usuario = nuevo_usuario()
    otro_secreto = token_con(usuario.id, clave="otro-secreto-distinto-de-32-caracteres-o-mas")
    sin_firma = {
        "Authorization": "Bearer "
        + jwt.encode(
            {"sub": str(usuario.id), "exp": datetime.now(UTC) + timedelta(minutes=5)},
            key=None,
            algorithm="none",
        )
    }
    for cabeceras in (otro_secreto, sin_firma):
        respuesta = api.get("/api/auth/yo", headers=cabeceras)
        assert respuesta.status_code == 401
        assert codigo(respuesta) == "TOKEN_INVALIDO"


def test_token_de_un_usuario_que_ya_no_existe(api, nuevo_usuario):
    respuesta = api.get("/api/auth/yo", headers=token_con(usuario_id=999))
    assert respuesta.status_code == 401
    assert codigo(respuesta) == "TOKEN_INVALIDO"


def test_ca_m1_05_vendedor_recibe_403_en_ruta_de_administrador(api, nuevo_usuario, cabecera):
    vendedor = nuevo_usuario(rol=Rol.VENDEDOR.value)
    respuesta = api.get("/api/prueba/solo-admin", headers=cabecera(vendedor))
    assert respuesta.status_code == 403
    assert codigo(respuesta) == "PERMISO_DENEGADO"


def test_ca_m1_05_administrador_si_entra_y_ambos_roles_en_ruta_comun(api, nuevo_usuario, cabecera):
    admin = nuevo_usuario(email="admin@x.com", rol=Rol.ADMINISTRADOR.value)
    vendedor = nuevo_usuario(email="ven@x.com", rol=Rol.VENDEDOR.value)
    assert api.get("/api/prueba/solo-admin", headers=cabecera(admin)).status_code == 200
    assert api.get("/api/prueba/cualquier-rol", headers=cabecera(vendedor)).status_code == 200
    assert api.get("/api/prueba/solo-admin").status_code == 401


def test_cambiar_el_rol_se_aplica_con_el_mismo_token(api, motor, nuevo_usuario, cabecera):
    usuario = nuevo_usuario(rol=Rol.ADMINISTRADOR.value)
    cabeceras = cabecera(usuario)
    assert api.get("/api/prueba/solo-admin", headers=cabeceras).status_code == 200

    with motor.begin() as conexion:
        conexion.execute(text("UPDATE usuarios SET rol = 'vendedor'"))

    respuesta = api.get("/api/prueba/solo-admin", headers=cabeceras)
    assert respuesta.status_code == 403
    assert codigo(respuesta) == "PERMISO_DENEGADO"


def test_ca_m1_06_token_anterior_de_usuario_desactivado(api, motor, nuevo_usuario, cabecera):
    usuario = nuevo_usuario()
    cabeceras = cabecera(usuario)
    assert api.get("/api/auth/yo", headers=cabeceras).status_code == 200

    with motor.begin() as conexion:
        conexion.execute(text("UPDATE usuarios SET activo = false"))

    for ruta in ("/api/auth/yo", "/api/prueba/cualquier-rol"):
        respuesta = api.get(ruta, headers=cabeceras)
        assert respuesta.status_code == 403
        assert codigo(respuesta) == "USUARIO_INACTIVO"
