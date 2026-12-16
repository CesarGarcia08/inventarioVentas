"""Cliente MCP real del agente (issue #13): proceso hijo por stdio, entorno y cierre.

Usa un servidor MCP falso (sin base de datos) y, aparte, el arranque real de `mcp_server` con una
base apagada. Los procesos hijo deben quedar siempre cerrados.
"""

import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from mcp import StdioServerParameters
from mcp.client.stdio import get_default_environment

from app.agent import mcp_cliente
from app.agent.agente import Agente
from app.agent.bucle import SIN_DATOS
from app.agent.errores import AsistenteNoDisponible
from app.agent.mcp_cliente import fabrica_real, parametros_mcp, python_de_mcp
from app.config import Settings
from tests.asistente_falsos import ModeloConGuion, decir, llamar

FALSO = Path(__file__).with_name("servidor_mcp_falso.py")
HOY = __import__("datetime").date(2026, 12, 15)


def ajustes(**extra) -> Settings:
    return Settings(
        database_url="postgresql+psycopg://x@127.0.0.1:1/y",
        jwt_secret="s" * 40,
        _env_file=None,
        **extra,
    )


def vivo(pid: int) -> bool:
    if sys.platform == "win32":
        salida = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True
        ).stdout
        return str(pid) in salida
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def esperar_cierre(pid: int, segundos: float = 10) -> bool:
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if not vivo(pid):
            return True
        time.sleep(0.2)
    return False


@pytest.fixture
def falso(monkeypatch, tmp_path):
    """Hace que el agente lance el servidor falso en el modo pedido."""
    archivo_pid = tmp_path / "pid.txt"

    def usar(modo: str):
        def parametros(_ajustes):
            return StdioServerParameters(
                command=sys.executable,
                args=[str(FALSO), modo, str(archivo_pid)],
                env={"PYTHONUTF8": "1"},
            )

        monkeypatch.setattr(mcp_cliente, "parametros_mcp", parametros)
        return archivo_pid

    return usar


def agente(modelo):
    return Agente(modelo, fabrica_real(ajustes()))


def preguntar(ag):
    return asyncio.run(ag.consultar("¿Y las tallas?", HOY))


def test_el_cliente_real_llama_la_herramienta_y_cierra_el_proceso(falso):
    archivo_pid = falso("ok")
    modelo = ModeloConGuion(
        llamar("mas_vendidos", desde="2026-12-01", hasta="2026-12-31", agrupar_por="talla"),
        decir("La talla 32 fue la más vendida."),
    )
    resultado = preguntar(agente(modelo))
    assert resultado.herramientas_usadas[0]["nombre"] == "mas_vendidos"
    assert "'unidades': 14" in str(resultado.herramientas_usadas[0]["resultado"])  # salió del MCP
    assert "fue la más vendida" not in resultado.respuesta  # el texto del modelo no se entrega
    assert esperar_cierre(int(archivo_pid.read_text())), "el proceso MCP quedó vivo"


def test_el_hijo_no_hereda_secretos_del_backend(falso, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "secreto-que-no-debe-pasar")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:clave@h/b")
    archivo_pid = falso("ok")
    preguntar(agente(ModeloConGuion(llamar("stock_bajo"), decir("Nada."))))
    assert Path(str(archivo_pid) + ".env").read_text() == ""


def test_el_entorno_real_del_hijo_solo_lleva_lo_necesario(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "secreto-que-no-debe-pasar")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:clave@h/b")
    params = parametros_mcp(ajustes(mcp_database_url="postgresql+psycopg://mcp_lector:c@h/b"))
    efectivo = get_default_environment() | (params.env or {})
    assert "JWT_SECRET" not in efectivo and "DATABASE_URL" not in efectivo
    assert efectivo["MCP_DATABASE_URL"].startswith("postgresql+psycopg://mcp_lector:")
    assert params.args == ["-m", "percha_mcp"] and Path(params.cwd).name == "mcp_server"
    assert not params.command.endswith(("uv", "uv.exe"))  # python -m, nunca un .exe de uv


def test_python_por_defecto_es_la_venv_de_mcp_server():
    ruta = python_de_mcp(ajustes())
    assert ruta.parts[-3].endswith(".venv") or ruta.parts[-2:] == ("bin", "python")
    assert "mcp_server" in ruta.parts


def test_mcp_sin_instalar_da_no_disponible():
    ag = Agente(
        ModeloConGuion(decir("x")),
        fabrica_real(ajustes(mcp_python=str(Path(__file__).with_name("no_existe.exe")))),
    )
    with pytest.raises(AsistenteNoDisponible):
        preguntar(ag)


def test_un_servidor_con_una_herramienta_de_mas_se_rechaza(falso):
    archivo_pid = falso("extra")
    modelo = ModeloConGuion(llamar("stock_bajo"), decir("x"))
    with pytest.raises(AsistenteNoDisponible):
        preguntar(agente(modelo))
    assert modelo.llamadas == []  # ni siquiera se le habló al modelo
    assert esperar_cierre(int(archivo_pid.read_text()))


def test_un_error_de_la_herramienta_no_da_cifras(falso):
    falso("error")
    modelo = ModeloConGuion(llamar("consultar_stock", sku="X"), decir("Hay 40 unidades de X."))
    resultado = preguntar(agente(modelo))
    assert resultado.respuesta == SIN_DATOS and resultado.herramientas_usadas == []
    assert "ERROR" in modelo.llamadas[1]["mensajes"][-1]["content"]


def test_si_el_proceso_mcp_muere_a_mitad_es_503_y_no_se_cuelga(falso):
    falso("muere")
    inicio = time.monotonic()
    with pytest.raises(AsistenteNoDisponible):
        preguntar(agente(ModeloConGuion(llamar("stock_bajo"), decir("x"))))
    assert time.monotonic() - inicio < 30


def test_mcp_server_real_sin_base_da_no_disponible_sin_mostrar_la_clave(caplog):
    python = python_de_mcp(ajustes())
    if not python.is_file():
        if os.getenv("CI"):
            pytest.fail("En CI mcp_server/.venv es obligatoria (uv sync en mcp_server).")
        pytest.skip("mcp_server/.venv no existe: ejecuta `uv sync` en mcp_server.")
    url = "postgresql+psycopg://mcp_lector:CLAVE-SECRETA-X@127.0.0.1:1/percha"
    ag = Agente(ModeloConGuion(decir("x")), fabrica_real(ajustes(mcp_database_url=url)))
    inicio = time.monotonic()
    with pytest.raises(AsistenteNoDisponible) as error:
        preguntar(ag)
    assert time.monotonic() - inicio < 60
    assert "CLAVE-SECRETA-X" not in error.value.mensaje
    assert "CLAVE-SECRETA-X" not in caplog.text


def test_con_tiempo_agotado_el_proceso_mcp_tambien_se_cierra(falso):
    from app.agent.errores import AsistenteTiempoAgotado

    archivo_pid = falso("ok")
    ag = Agente(ModeloConGuion(decir("x"), demora=5), fabrica_real(ajustes()), tiempo_total=4)
    with pytest.raises(AsistenteTiempoAgotado):
        preguntar(ag)
    assert esperar_cierre(int(archivo_pid.read_text())), "el proceso MCP quedó vivo"


def test_un_tiempo_agotado_de_call_tool_se_traduce_a_tiempo_agotado(falso):
    from app.agent.errores import AsistenteTiempoAgotado

    falso("lento")

    async def llamar_lento():
        async with fabrica_real(ajustes())() as sesion:
            await sesion.llamar("stock_bajo", {}, 1.0)  # el servidor tarda 20 s

    inicio = time.monotonic()
    with pytest.raises(AsistenteTiempoAgotado):
        asyncio.run(llamar_lento())
    assert time.monotonic() - inicio < 15
