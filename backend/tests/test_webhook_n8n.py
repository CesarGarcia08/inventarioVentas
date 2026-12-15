"""Envío real del webhook (issue #11) contra un servidor HTTP falso local, sin n8n."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.config import Settings
from app.services.alertas import ConfigWebhook, ErrorWebhook
from app.services.alertas import publicar as publicar_real  # la copia real, no la de conftest

CARGA = {"alerta_id": 1, "sku": "JEAN-32-NEG", "stock": 2}


class Receptor:
    def __init__(self) -> None:
        self.recibidos: list[tuple[str, dict, bytes]] = []
        self.respuesta = (200, {})
        self.demora = 0.0
        recibidos = self.recibidos
        yo = self

        class Manejador(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                cuerpo = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                recibidos.append((self.path, dict(self.headers), cuerpo))
                time.sleep(yo.demora)
                codigo, cabeceras = yo.respuesta
                self.send_response(codigo)
                for nombre, valor in cabeceras.items():
                    self.send_header(nombre, valor)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args):
                pass

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        self.puerto = self.servidor.server_address[1]
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.puerto}/webhook/percha"

    def cerrar(self) -> None:
        self.servidor.shutdown()
        self.servidor.server_close()


@pytest.fixture
def receptor():
    receptor = Receptor()
    yield receptor
    receptor.cerrar()


def test_envia_un_post_json_con_la_carga(receptor):
    publicar_real(receptor.url, CARGA, None, 2)

    ((ruta, cabeceras, cuerpo),) = receptor.recibidos
    assert ruta == "/webhook/percha"
    assert cabeceras["Content-Type"].startswith("application/json")
    assert json.loads(cuerpo) == CARGA
    assert "X-Percha-Secreto" not in cabeceras


def test_el_secreto_compartido_es_opcional_y_va_en_una_cabecera(receptor):
    publicar_real(receptor.url, CARGA, "clave-compartida", 2)
    assert receptor.recibidos[0][1]["X-Percha-Secreto"] == "clave-compartida"


def test_un_estado_que_no_es_2xx_es_un_fallo_sin_la_url(receptor):
    receptor.respuesta = (500, {})
    with pytest.raises(ErrorWebhook) as error:
        publicar_real(receptor.url, CARGA, "clave-compartida", 2)
    assert str(error.value) == "n8n respondió con HTTP 500"
    assert str(receptor.puerto) not in str(error.value)


def test_no_sigue_redirecciones(receptor):
    destino = Receptor()
    try:
        receptor.respuesta = (307, {"Location": destino.url})
        with pytest.raises(ErrorWebhook, match="HTTP 307"):
            publicar_real(receptor.url, CARGA, "clave-compartida", 2)
        assert destino.recibidos == []  # ni el cuerpo ni el secreto salieron hacia otro lado
    finally:
        destino.cerrar()


def test_el_tiempo_limite_corta_un_n8n_lento(receptor):
    receptor.demora = 1.5
    inicio = time.monotonic()
    with pytest.raises(ErrorWebhook, match="no respondió a tiempo"):
        publicar_real(receptor.url, CARGA, None, 0.3)
    assert time.monotonic() - inicio < 1.2


def test_n8n_apagado_es_un_fallo_corto_sin_la_url():
    receptor = Receptor()
    url = receptor.url
    receptor.cerrar()  # el puerto queda sin nadie escuchando
    with pytest.raises(ErrorWebhook) as error:
        publicar_real(url, CARGA, "clave-compartida", 5)
    # En Windows un puerto cerrado tarda unos 2 s en rechazar; según el sistema es una de las dos.
    assert str(error.value) in ("no se pudo conectar con n8n", "n8n no respondió a tiempo")
    assert "127.0.0.1" not in str(error.value) and "clave" not in str(error.value)


@pytest.mark.parametrize(
    "url", ["ftp://x/y", "file:///etc/passwd", "javascript:1", "n8n", "http://"]
)
def test_solo_se_aceptan_urls_http_y_https(url):
    with pytest.raises(ErrorWebhook, match="no es una URL"):
        publicar_real(url, CARGA, None, 1)


# ---------- Configuración ----------


def test_la_configuracion_del_webhook_es_opcional(monkeypatch):
    ajustes = Settings(
        _env_file=None, database_url="postgresql+psycopg://u@h/x_test", jwt_secret="a" * 32
    )
    assert ajustes.n8n_webhook_url is None
    assert ajustes.n8n_webhook_secreto is None
    assert ajustes.n8n_timeout_segundos == 3.0


def test_el_secreto_no_aparece_en_el_repr_de_la_configuracion():
    ajustes = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://u@h/x_test",
        jwt_secret="a" * 32,
        n8n_webhook_secreto="muy-secreto-123",
    )
    assert "muy-secreto-123" not in repr(ajustes)
    assert "muy-secreto-123" not in str(ajustes)


def test_configuracion_lee_la_url_vacia_como_sin_configurar(monkeypatch):
    from app.services import alertas

    monkeypatch.undo()  # recupera `configuracion` real (la fixture autouse la había sustituido)
    for nombre, valor in {"N8N_WEBHOOK_URL": "  ", "N8N_WEBHOOK_SECRETO": ""}.items():
        monkeypatch.setenv(nombre, valor)
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        config = alertas.configuracion()
        assert config == ConfigWebhook(None, None, 3.0)
    finally:
        get_settings.cache_clear()


# ---------- Ruta completa: venta -> alerta -> `_enviar_una` -> HTTP real -> estado ----------


def test_la_ruta_completa_envia_un_post_real_y_marca_la_alerta_enviada(
    api, admin, tienda, receptor, monkeypatch
):
    from app.services import alertas

    monkeypatch.setattr(alertas, "publicar", publicar_real)
    monkeypatch.setattr(
        alertas, "configuracion", lambda: ConfigWebhook(receptor.url, "clave-compartida", 2.0)
    )
    api.patch("/api/variantes/2", json={"stock_minimo": 2}, headers=admin)

    venta = api.post(
        "/api/ventas", json={"articulos": [{"variante_id": 2, "cantidad": 1}]}, headers=admin
    )
    assert venta.status_code == 201
    alertas.esperar_envios()

    ((ruta, cabeceras, cuerpo),) = receptor.recibidos
    assert ruta == "/webhook/percha"
    assert cabeceras["X-Percha-Secreto"] == "clave-compartida"
    carga = json.loads(cuerpo)
    assert (carga["sku"], carga["stock"], carga["stock_minimo"]) == ("JEAN-32-NEG", 2, 2)
    alerta = api.get("/api/alertas-stock", headers=admin).json()["items"][0]
    assert (alerta["estado_envio"], alerta["error_envio"]) == ("enviada", None)


def test_la_ruta_completa_con_n8n_respondiendo_500_deja_la_alerta_fallida(
    api, admin, tienda, receptor, monkeypatch
):
    from app.services import alertas

    receptor.respuesta = (500, {})
    monkeypatch.setattr(alertas, "publicar", publicar_real)
    monkeypatch.setattr(alertas, "configuracion", lambda: ConfigWebhook(receptor.url, None, 2.0))
    api.patch("/api/variantes/2", json={"stock_minimo": 3}, headers=admin)  # 3 <= 3: alerta
    alertas.esperar_envios()

    alerta = api.get("/api/alertas-stock", headers=admin).json()["items"][0]
    assert (alerta["estado_envio"], alerta["error_envio"]) == (
        "fallida",
        "n8n respondió con HTTP 500",
    )
