"""Formato de error global (api.md, sección 1)."""

import logging

from tests.conftest import PASSWORD_PRUEBA


def test_404_usa_el_formato_global(api):
    respuesta = api.get("/api/no-existe")
    assert respuesta.status_code == 404
    assert respuesta.json() == {
        "error": {"codigo": "NO_ENCONTRADO", "mensaje": "El recurso no existe.", "detalle": None}
    }


def test_405_usa_el_formato_global(api):
    respuesta = api.get("/api/auth/login")
    assert respuesta.status_code == 405
    assert respuesta.json()["error"]["codigo"] == "METODO_NO_PERMITIDO"
    assert respuesta.headers["allow"] == "POST"


def test_422_lista_campo_y_problema_sin_repetir_lo_enviado(api, caplog):
    secreto = "contrasena-que-no-debe-aparecer-9876"
    with caplog.at_level(logging.DEBUG):
        respuesta = api.post(
            "/api/auth/login", json={"email": "", "password": secreto, "extra": secreto}
        )

    assert respuesta.status_code == 422
    error = respuesta.json()["error"]
    assert error["codigo"] == "VALIDACION_FALLIDA"
    assert {"campo": "email", "problema": "Texto demasiado corto."} in error["detalle"]
    assert {"campo": "extra", "problema": "Campo no permitido."} in error["detalle"]
    assert secreto not in respuesta.text
    assert secreto not in caplog.text


def test_422_con_campos_faltantes_y_tipo_incorrecto(api):
    respuesta = api.post("/api/auth/login", json={"password": 12345})
    campos = {d["campo"]: d["problema"] for d in respuesta.json()["error"]["detalle"]}
    assert respuesta.status_code == 422
    assert campos == {"email": "Campo obligatorio.", "password": "Debe ser un texto."}
    assert "12345" not in respuesta.text


def test_422_con_json_roto(api):
    respuesta = api.post(
        "/api/auth/login",
        content=b'{"email": "a@x.com", "password": "' + b"clave-rota",
        headers={"Content-Type": "application/json"},
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["codigo"] == "VALIDACION_FALLIDA"
    assert "clave-rota" not in respuesta.text


def test_500_no_filtra_detalles_pero_los_registra(api, caplog):
    with caplog.at_level(logging.ERROR):
        respuesta = api.get("/api/prueba/falla")

    assert respuesta.status_code == 500
    assert respuesta.json() == {
        "error": {
            "codigo": "ERROR_INTERNO",
            "mensaje": "Ocurrió un error inesperado.",
            "detalle": None,
        }
    }
    assert "detalle-interno-secreto" not in respuesta.text
    assert "RuntimeError" not in respuesta.text
    assert "detalle-interno-secreto" in caplog.text  # queda en el registro del servidor


def test_los_errores_registrados_no_contienen_la_contrasena(api, nuevo_usuario, caplog):
    nuevo_usuario()
    with caplog.at_level(logging.DEBUG):
        api.post("/api/auth/login", json={"email": "ana@x.com", "password": PASSWORD_PRUEBA + "x"})
        api.post("/api/auth/login", json={"email": "ana@x.com", "password": PASSWORD_PRUEBA})
    assert PASSWORD_PRUEBA not in caplog.text
