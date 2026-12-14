import logging

# Puerto 1: nadie escucha, simula PostgreSQL apagada. La clave es falsa a propósito.
URL_CAIDA = "postgresql+psycopg://usuario:clave-secreta-123@127.0.0.1:1/percha"


def test_salud_con_postgresql_real(cliente, url_base_real):
    respuesta = cliente(url_base_real).get("/api/salud")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok", "base_de_datos": "disponible"}


def test_salud_con_postgresql_caida(cliente, caplog):
    with caplog.at_level(logging.ERROR):
        respuesta = cliente(URL_CAIDA).get("/api/salud")

    assert respuesta.status_code == 503
    assert respuesta.json() == {"estado": "degradado", "base_de_datos": "no_disponible"}
    # No se filtra ninguna pista de la conexión.
    for secreto in ("clave-secreta-123", "usuario", "127.0.0.1", "psycopg"):
        assert secreto not in respuesta.text
    # El error no se pierde: queda en el registro del servidor.
    assert "No se pudo consultar PostgreSQL" in caplog.text
