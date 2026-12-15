"""Configuración del servidor MCP: su propia conexión, nunca la del backend (RN-25)."""

from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError

RAIZ_MCP = Path(__file__).resolve().parents[1]
RAIZ_REPOSITORIO = RAIZ_MCP.parent


class ErrorConfiguracion(Exception):
    """Falta o es inválida la configuración. El mensaje nunca incluye credenciales."""


class Ajustes(BaseSettings):
    # Lee `.env` de la raíz y de mcp_server/ (gana este último). `extra="ignore"`: ahí también
    # está DATABASE_URL, que este servidor no usa jamás. hide_input_in_errors: sin claves.
    model_config = SettingsConfigDict(
        env_file=(RAIZ_REPOSITORIO / ".env", RAIZ_MCP / ".env"),
        extra="ignore",
        hide_input_in_errors=True,
    )

    # postgresql+psycopg://mcp_lector:CLAVE@HOST:PUERTO/BASE
    mcp_database_url: str | None = None


def leer_url_conexion() -> str:
    """La URL de MCP_DATABASE_URL. Sin ella el servidor no arranca; no hay valor de respaldo."""
    try:
        url = Ajustes().mcp_database_url
    except ValidationError:  # pragma: no cover
        raise ErrorConfiguracion("La configuración del servidor MCP no es válida.") from None
    if not url or not url.strip():
        raise ErrorConfiguracion(
            "Falta la variable de entorno MCP_DATABASE_URL (conexión del usuario de solo lectura "
            "`mcp_lector`). Defínela en la terminal o en .env; el servidor MCP no usa "
            "DATABASE_URL. Formato: postgresql+psycopg://mcp_lector:CLAVE@localhost:5432/percha"
        )
    try:
        valida = make_url(url.strip())
    except ArgumentError:
        raise ErrorConfiguracion(
            "MCP_DATABASE_URL no tiene un formato válido (se espera "
            "postgresql+psycopg://USUARIO:CLAVE@HOST:PUERTO/BASE)."
        ) from None
    if valida.get_backend_name() != "postgresql" or not valida.database:
        raise ErrorConfiguracion(
            "MCP_DATABASE_URL debe ser una conexión de PostgreSQL con el nombre de la base."
        )
    return url.strip()
