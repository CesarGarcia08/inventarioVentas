"""Cliente de Ollama (issue #13): errores claros sin detalles internos, contra un servidor local.

Más una prueba opcional contra Ollama real, omitida por defecto (ver el final del archivo).
"""

import asyncio
import json
import os
import threading
import time
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.agent.agente import Agente
from app.agent.errores import AsistenteNoDisponible, AsistenteTiempoAgotado
from app.agent.ollama import ClienteOllama
from tests.asistente_falsos import McpFalso


class _Ollama(BaseHTTPRequestHandler):
    comportamiento = "ok"
    recibido: list[dict] = []

    def do_POST(self):
        cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).recibido.append(cuerpo)
        modo = type(self).comportamiento
        if modo == "lento":
            time.sleep(2)
        if modo == "sin_modelo":
            self._enviar(404, {"error": "model 'qwen2.5:3b' not found"})
        elif modo == "error":
            self._enviar(500, {"error": "fallo-interno-de-ollama"})
        elif modo == "basura":
            self._enviar(200, {"otra": "cosa"})
        else:
            self._enviar(200, {"message": {"role": "assistant", "content": "hola"}})

    def _enviar(self, estado, cuerpo):
        datos = json.dumps(cuerpo).encode()
        self.send_response(estado)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        try:
            self.wfile.write(datos)
        except OSError:
            pass

    def log_message(self, *args):
        pass


@pytest.fixture
def ollama_falso():
    servidor = HTTPServer(("127.0.0.1", 0), _Ollama)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    _Ollama.recibido = []
    _Ollama.comportamiento = "ok"
    yield f"http://127.0.0.1:{servidor.server_port}"
    servidor.shutdown()


def chat(url, timeout=5):
    cliente = ClienteOllama(url, "qwen2.5:3b")
    return asyncio.run(cliente.chat([{"role": "user", "content": "hola"}], [], timeout))


def test_respuesta_normal_y_cuerpo_enviado(ollama_falso):
    assert chat(ollama_falso)["content"] == "hola"
    enviado = _Ollama.recibido[0]
    assert enviado["model"] == "qwen2.5:3b" and enviado["stream"] is False
    assert enviado["think"] is False and "tools" not in enviado  # lista vacía: sin herramientas
    assert enviado["options"]["temperature"] == 0


def test_ollama_apagado_es_no_disponible_sin_detalles():
    with pytest.raises(AsistenteNoDisponible) as error:
        chat("http://127.0.0.1:1")
    assert "127.0.0.1" not in error.value.mensaje and "Connect" not in error.value.mensaje


def test_url_mal_escrita_es_no_disponible():
    with pytest.raises(AsistenteNoDisponible):
        chat("esto no es una url")


def test_modelo_ausente_da_un_mensaje_claro(ollama_falso):
    _Ollama.comportamiento = "sin_modelo"
    with pytest.raises(AsistenteNoDisponible) as error:
        chat(ollama_falso)
    assert "modelo" in error.value.mensaje and "qwen2.5" not in error.value.mensaje


@pytest.mark.parametrize("modo", ["error", "basura"])
def test_errores_y_respuestas_raras_son_no_disponible_sin_eco(ollama_falso, modo):
    _Ollama.comportamiento = modo
    with pytest.raises(AsistenteNoDisponible) as error:
        chat(ollama_falso)
    assert "fallo-interno" not in error.value.mensaje


def test_ollama_lento_da_tiempo_agotado(ollama_falso):
    _Ollama.comportamiento = "lento"
    with pytest.raises(AsistenteTiempoAgotado):
        chat(ollama_falso, timeout=0.5)


def test_agente_con_ollama_apagado_cierra_el_mcp_y_da_503():
    mcp = McpFalso()
    agente = Agente(ClienteOllama("http://127.0.0.1:1", "qwen2.5:3b"), mcp.fabrica())
    with pytest.raises(AsistenteNoDisponible):
        asyncio.run(agente.consultar("hola", date(2026, 12, 15)))
    assert mcp.cerrado


# ---------- Opcional: Ollama real (omitida por defecto) ----------
# $env:PERCHA_PRUEBA_OLLAMA="1"; uv run python -m pytest tests/test_asistente_ollama.py -m ollama -s
# Necesita Ollama con qwen2.5:3b y mcp_server/.venv. Usa MCP_DATABASE_URL del entorno o del .env,
# que debe apuntar a una base de PRUEBAS con datos de jeans (rol de solo lectura).


PREGUNTAS_REALES = [
    "¿Qué tallas de jeans se vendieron más este mes?",
    "¿Qué productos tienen poco stock?",
]


@pytest.mark.ollama
@pytest.mark.parametrize("pregunta", PREGUNTAS_REALES)
@pytest.mark.skipif(
    os.environ.get("PERCHA_PRUEBA_OLLAMA") != "1",
    reason="Prueba con Ollama real: define PERCHA_PRUEBA_OLLAMA=1 para correrla.",
)
def test_ollama_real_responde_con_datos_del_mcp(pregunta):
    """Imprime por pregunta el tiempo, las herramientas con sus argumentos y la respuesta (-s)."""
    from app import reloj
    from app.agent.mcp_cliente import fabrica_real
    from app.config import Settings

    ajustes = Settings()
    agente = Agente(
        ClienteOllama(ajustes.ollama_url, ajustes.ollama_modelo),
        fabrica_real(ajustes),
        tiempo_total=ajustes.asistente_tiempo_total_s,
        max_vueltas=ajustes.asistente_max_vueltas,
        max_resultado=ajustes.asistente_max_resultado,
        presupuesto_resultados=ajustes.asistente_presupuesto_resultados,
    )
    inicio = time.monotonic()
    resultado = asyncio.run(agente.consultar(pregunta, reloj.hoy()))
    print(f"\n=== {pregunta}\n tiempo: {time.monotonic() - inicio:.1f} s")
    for h in resultado.herramientas_usadas:
        print(f" herramienta: {h['nombre']} {json.dumps(h['argumentos'], ensure_ascii=False)}")
        print(f"   resultado: {json.dumps(h['resultado'], ensure_ascii=False)[:300]}")
    if not resultado.herramientas_usadas:
        print(" herramientas: ninguna")
    print(f" respuesta: {resultado.respuesta}")
    assert "<think>" not in resultado.respuesta
    assert resultado.herramientas_usadas or resultado.respuesta
