"""Servidor MCP falso (stdio) para probar el cliente real del agente sin base de datos.

Uso: `python servidor_mcp_falso.py <modo> <archivo_pid>`. Modos: ok, extra (una herramienta de
más), error (las herramientas devuelven un error), lento (tardan 20 s), muere (el proceso
sale al primer uso).
"""

import os
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

modo = sys.argv[1]
Path(sys.argv[2]).write_text(str(os.getpid()), encoding="utf-8")
# Evidencia de que el hijo NO heredó secretos del backend.
Path(sys.argv[2] + ".env").write_text(
    ",".join(
        sorted(k for k in ("JWT_SECRET", "DATABASE_URL", "MCP_DATABASE_URL") if k in os.environ)
    ),
    encoding="utf-8",
)

servidor = MCPServer("falso")


def _usar():
    if modo == "muere":
        os._exit(3)
    if modo == "lento":
        import time

        time.sleep(20)
    if modo == "error":
        raise ToolError("No existe la categoría 'X'.")


@servidor.tool()
def consultar_stock(sku: str | None = None) -> dict:
    _usar()
    return {"total": 1, "items": [{"producto": "Jean slim", "stock": 3}]}


@servidor.tool()
def stock_bajo() -> dict:
    _usar()
    return {"total": 0, "items": []}


@servidor.tool()
def ventas_por_periodo(desde: str, hasta: str) -> dict:
    _usar()
    return {"dias": []}


@servidor.tool()
def mas_vendidos(desde: str, hasta: str, agrupar_por: str = "producto") -> dict:
    _usar()
    return {"agrupar_por": agrupar_por, "items": [{"grupo": "32", "unidades": 14}]}


@servidor.tool()
def valor_inventario() -> dict:
    _usar()
    return {"unidades": 5}


if modo == "extra":

    @servidor.tool()
    def borrar_todo() -> dict:
        return {}


servidor.run("stdio")
