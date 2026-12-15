"""Cliente MCP por stdio: lanza `mcp_server` como proceso hijo y lo cierra siempre (RN-25, RN-26).

El hijo corre con la venv propia de `mcp_server` y `python -m percha_mcp` (sin `.exe` que Windows
pueda bloquear). Solo recibe el entorno mínimo del SDK más `MCP_DATABASE_URL`: nunca `JWT_SECRET`
ni `DATABASE_URL`. Limitación: `mcp_server` lee por su cuenta el `.env` de la raíz del repositorio
(donde están esas variables), pero las ignora y no las usa.
"""

import json
import logging
import sys
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from mcp import Client, MCPError, StdioServerParameters
from mcp_types import REQUEST_TIMEOUT

from app.agent.errores import AsistenteNoDisponible, AsistenteTiempoAgotado, ErrorAsistente
from app.agent.herramientas import NOMBRES
from app.config import Settings

logger = logging.getLogger(__name__)

RAIZ_REPOSITORIO = Path(__file__).resolve().parents[3]
RAIZ_MCP = RAIZ_REPOSITORIO / "mcp_server"


@dataclass
class ResultadoMcp:
    datos: Any  # JSON de la herramienta (o el texto del error)
    es_error: bool


class SesionMcp(Protocol):
    async def llamar(self, nombre: str, argumentos: dict[str, Any], timeout: float) -> ResultadoMcp:
        """Ejecuta una herramienta. Solo se le pasan nombres de la lista blanca ya validados."""
        ...


class FabricaMcp(Protocol):
    """Abre el MCP y entrega una sesión; al salir, el proceso hijo queda cerrado."""

    def __call__(self) -> AbstractAsyncContextManager[SesionMcp]: ...


def python_de_mcp(ajustes: Settings) -> Path:
    if ajustes.mcp_python:
        return Path(ajustes.mcp_python)
    sub = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    return RAIZ_MCP / ".venv" / sub


def parametros_mcp(ajustes: Settings) -> StdioServerParameters:
    """Parámetros del proceso hijo, o AsistenteNoDisponible si el MCP no está configurado."""
    python = python_de_mcp(ajustes)
    if not python.is_file() or not (RAIZ_MCP / "percha_mcp").is_dir():
        logger.warning("El servidor MCP no está instalado (falta su venv en mcp_server)")
        raise AsistenteNoDisponible()
    entorno = {"PYTHONUTF8": "1"}
    if ajustes.mcp_database_url:
        entorno["MCP_DATABASE_URL"] = ajustes.mcp_database_url
    return StdioServerParameters(
        command=str(python), args=["-m", "percha_mcp"], env=entorno, cwd=str(RAIZ_MCP)
    )


class _SesionReal:
    def __init__(self, cliente: Client):
        self._cliente = cliente

    async def llamar(self, nombre: str, argumentos: dict[str, Any], timeout: float) -> ResultadoMcp:
        try:
            resultado = await self._cliente.call_tool(
                nombre, argumentos, read_timeout_seconds=max(timeout, 1.0)
            )
        except MCPError as error:
            # El SDK reporta el tiempo agotado de una llamada como MCPError(REQUEST_TIMEOUT).
            if error.code == REQUEST_TIMEOUT:
                raise AsistenteTiempoAgotado() from None
            raise
        datos: Any = resultado.structured_content
        if datos is None:
            datos = "\n".join(
                parte.text for parte in resultado.content if getattr(parte, "type", "") == "text"
            )
            try:  # el JSON que viene como texto se vuelve a compactar
                datos = json.loads(datos)
            except ValueError:
                pass
        return ResultadoMcp(datos=datos, es_error=bool(resultado.is_error))


def _hojas(error: BaseException) -> list[BaseException]:
    if isinstance(error, BaseExceptionGroup):
        return [hoja for sub in error.exceptions for hoja in _hojas(sub)]
    return [error]


def fabrica_real(ajustes: Settings) -> FabricaMcp:
    @asynccontextmanager
    async def abrir() -> AsyncIterator[SesionMcp]:
        parametros = parametros_mcp(ajustes)
        try:
            async with Client(parametros) as cliente:
                disponibles = {h.name for h in (await cliente.list_tools()).tools}
                if disponibles != NOMBRES:
                    # Otro servidor o una versión distinta: no se usa (lista blanca estricta).
                    logger.error("El servidor MCP no expone exactamente las cinco herramientas")
                    raise AsistenteNoDisponible()
                yield _SesionReal(cliente)
        except ErrorAsistente:
            raise
        except BaseExceptionGroup as grupo:
            # Un error del ciclo (p. ej. tiempo agotado) viaja dentro del grupo del SDK: se rescata.
            hojas = _hojas(grupo)
            propio = next((h for h in hojas if isinstance(h, ErrorAsistente)), None)
            if propio is not None:
                raise propio from None
            if any(not isinstance(h, Exception) for h in hojas):
                raise  # cancelación o salida: no se disfraza
            # Si el hijo murió al arrancar (MCP_DATABASE_URL ausente, rol con demasiado poder, base
            # apagada) el SDK lo reporta como un grupo de errores. Solo el tipo, sin detalles.
            logger.warning("El servidor MCP falló (%s)", type(grupo).__name__)
            raise AsistenteNoDisponible() from None
        except OSError as error:
            logger.warning("No se pudo lanzar el servidor MCP (%s)", type(error).__name__)
            raise AsistenteNoDisponible() from None
        except Exception as error:
            logger.error(
                "Falla inesperada del cliente MCP (%s)", type(error).__name__, exc_info=True
            )
            raise AsistenteNoDisponible() from None

    return abrir
