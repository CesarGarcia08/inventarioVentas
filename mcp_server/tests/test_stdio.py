"""Arranque real del servidor como proceso aparte por stdio, como lo hará el agente (issue #13)."""

import os
import subprocess
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters

from percha_mcp.servidor import HERRAMIENTAS
from tests.conftest import RAIZ_MCP


def parametros(url: str) -> StdioServerParameters:
    entorno = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    entorno["MCP_DATABASE_URL"] = url
    return StdioServerParameters(
        command=sys.executable, args=["-m", "percha_mcp"], env=entorno, cwd=str(RAIZ_MCP)
    )


def test_proceso_stdio_lista_y_ejecuta_las_herramientas(url_lector, tienda):
    async def ejecutar():
        async with Client(parametros(url_lector)) as cliente:
            nombres = sorted(h.name for h in (await cliente.list_tools()).tools)
            valor = await cliente.call_tool("valor_inventario", {})
            return nombres, valor

    nombres, valor = anyio.run(ejecutar)
    assert nombres == sorted(HERRAMIENTAS)
    assert not valor.is_error
    assert valor.structured_content == tienda.get("/api/reportes/valor-inventario")


def test_proceso_stdio_se_niega_con_un_rol_con_poder(url_base_real, motor_admin):
    """Con la URL del dueño de las tablas el proceso no arranca y lo dice por stderr."""
    entorno = {**os.environ, "MCP_DATABASE_URL": url_base_real}
    resultado = subprocess.run(
        [sys.executable, "-m", "percha_mcp"],
        cwd=RAIZ_MCP,
        env=entorno,
        capture_output=True,
        text=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )
    assert resultado.returncode == 2
    assert "solo lectura" in resultado.stderr and resultado.stdout == ""


@pytest.mark.parametrize("url", ["postgresql+psycopg://mcp_lector:CLAVE-X@127.0.0.1:1/percha"])
def test_proceso_stdio_con_la_base_apagada_no_muestra_la_clave(url):
    resultado = subprocess.run(
        [sys.executable, "-m", "percha_mcp"],
        cwd=RAIZ_MCP,
        env={**os.environ, "MCP_DATABASE_URL": url},
        capture_output=True,
        text=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )
    assert resultado.returncode == 2 and "CLAVE-X" not in resultado.stderr + resultado.stdout
