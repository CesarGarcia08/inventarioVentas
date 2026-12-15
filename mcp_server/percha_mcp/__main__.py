"""Arranque: `uv run python -m percha_mcp` (transporte stdio).

Por stdout solo viaja el protocolo MCP: los mensajes de error van a stderr.
"""

import logging
import sys

from percha_mcp.config import ErrorConfiguracion, leer_url_conexion
from percha_mcp.servidor import ErrorRol, crear_motor, crear_servidor, verificar_rol


def main() -> int:
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    try:
        motor = crear_motor(leer_url_conexion())
        verificar_rol(motor)
    except (ErrorConfiguracion, ErrorRol) as error:
        print(f"Servidor MCP de Percha: {error}", file=sys.stderr)
        return 2
    crear_servidor(motor).run("stdio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
