"""POST /api/auth/login y GET /api/auth/yo (CA-M1-01, 02, 03, 06)."""

import pytest
from sqlalchemy import text

from app import seguridad
from app.models import Rol
from tests.conftest import PASSWORD_PRUEBA


def login(api, email="ana@x.com", password=PASSWORD_PRUEBA):
    return api.post("/api/auth/login", json={"email": email, "password": password})


def test_ca_m1_01_login_correcto(api, nuevo_usuario):
    usuario = nuevo_usuario(rol=Rol.ADMINISTRADOR.value)

    respuesta = login(api)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["token_type"] == "bearer"
    assert cuerpo["expira_en"] == 3600
    assert cuerpo["access_token"]
    assert cuerpo["usuario"] == {
        "id": usuario.id,
        "nombre": "Ana Pérez",
        "email": "ana@x.com",
        "rol": "administrador",
    }


def test_yo_devuelve_el_usuario_del_token(api, nuevo_usuario):
    nuevo_usuario(rol=Rol.VENDEDOR.value)
    token = login(api).json()["access_token"]

    respuesta = api.get("/api/auth/yo", headers={"Authorization": f"Bearer {token}"})

    assert respuesta.status_code == 200
    assert set(respuesta.json()) == {"id", "nombre", "email", "rol"}
    assert respuesta.json()["rol"] == "vendedor"


def test_ca_m1_02_la_contrasena_se_guarda_como_hash_argon2(motor, nuevo_usuario):
    nuevo_usuario()

    with motor.connect() as conexion:
        guardado = conexion.execute(text("SELECT password_hash FROM usuarios")).scalar_one()
        # Ningún texto de ninguna columna contiene la contraseña.
        filas = conexion.execute(text("SELECT usuarios::text FROM usuarios")).scalars().all()

    assert guardado.startswith("$argon2")
    assert PASSWORD_PRUEBA not in guardado
    assert all(PASSWORD_PRUEBA not in fila for fila in filas)


def test_ca_m1_03_contrasena_incorrecta(api, nuevo_usuario):
    nuevo_usuario()
    respuesta = login(api, password="incorrecta")
    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["codigo"] == "CREDENCIALES_INVALIDAS"


def test_ca_m1_03_correo_inexistente_responde_igual(api, nuevo_usuario):
    nuevo_usuario()
    mala_clave = login(api, password="incorrecta")
    sin_correo = login(api, email="nadie@x.com")
    # Mismo estado y mismo cuerpo: no se revela si el correo existe.
    assert sin_correo.status_code == mala_clave.status_code == 401
    assert sin_correo.json() == mala_clave.json()


def test_correo_inexistente_tambien_verifica_un_hash(api, nuevo_usuario, monkeypatch):
    """Contra el cronometraje: sin usuario igual se hace una verificación Argon2."""
    nuevo_usuario()
    llamadas = []
    original = seguridad.verificar_password
    monkeypatch.setattr(
        "app.services.autenticacion.verificar_password",
        lambda password, hash_: llamadas.append(hash_) or original(password, hash_),
    )

    login(api, email="nadie@x.com")

    assert llamadas == [seguridad.hash_falso()]


def test_correo_sin_distinguir_mayusculas_ni_espacios(api, nuevo_usuario):
    nuevo_usuario(email="Ana@X.com")
    assert login(api, email="  ANA@x.COM  ").status_code == 200


def test_la_contrasena_no_se_recorta(api, nuevo_usuario):
    nuevo_usuario(password="  con espacios  ")
    assert login(api, password="  con espacios  ").status_code == 200
    assert login(api, password="con espacios").status_code == 401


@pytest.mark.parametrize("password", ["x" * 256, "contraseña-ñandú-€-日本語-🔑", "a" * 200 + "ñ"])
def test_login_con_contrasenas_largas_y_unicode(api, nuevo_usuario, password):
    nuevo_usuario(password=password)
    assert login(api, password=password).status_code == 200
    assert login(api, password=password[:-1]).status_code == 401


def test_contrasena_demasiado_larga_se_rechaza_sin_hashearla(api, nuevo_usuario):
    nuevo_usuario()
    respuesta = login(api, password="x" * 257)
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["codigo"] == "VALIDACION_FALLIDA"


def test_login_rechaza_campos_desconocidos(api, nuevo_usuario):
    nuevo_usuario()
    respuesta = api.post(
        "/api/auth/login",
        json={"email": "ana@x.com", "password": PASSWORD_PRUEBA, "rol": "administrador"},
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["detalle"] == [
        {"campo": "rol", "problema": "Campo no permitido."}
    ]


def test_ca_m1_06_usuario_inactivo_no_inicia_sesion(api, motor, nuevo_usuario):
    nuevo_usuario()
    with motor.begin() as conexion:
        conexion.execute(text("UPDATE usuarios SET activo = false"))

    respuesta = login(api)

    assert respuesta.status_code == 403
    assert respuesta.json()["error"]["codigo"] == "USUARIO_INACTIVO"


def test_usuario_inactivo_con_contrasena_mala_no_revela_su_estado(api, motor, nuevo_usuario):
    nuevo_usuario()
    with motor.begin() as conexion:
        conexion.execute(text("UPDATE usuarios SET activo = false"))

    respuesta = login(api, password="incorrecta")

    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["codigo"] == "CREDENCIALES_INVALIDAS"


def test_ninguna_respuesta_incluye_contrasena_ni_hash(api, nuevo_usuario):
    nuevo_usuario()
    ok = login(api)
    token = ok.json()["access_token"]
    yo = api.get("/api/auth/yo", headers={"Authorization": f"Bearer {token}"})
    mala = login(api, password="otra-clave-incorrecta")
    invalida = api.post("/api/auth/login", json={"email": "ana@x.com", "password": 5})

    for respuesta in (ok, yo, mala, invalida):
        assert (
            "password" not in respuesta.text.replace('"password"', "")
            or "password_hash" not in respuesta.text
        )
        assert "argon2" not in respuesta.text
        assert PASSWORD_PRUEBA not in respuesta.text
        assert "password_hash" not in respuesta.text
    assert "otra-clave-incorrecta" not in mala.text


def test_correo_con_caracter_nulo_se_rechaza_con_422(api):
    respuesta = api.post("/api/auth/login", json={"email": "a\x00@x.com", "password": "abc"})

    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["codigo"] == "VALIDACION_FALLIDA"
