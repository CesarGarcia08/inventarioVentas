"""Configuración leída de variables de entorno (o del archivo .env)."""

from decimal import Decimal
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Lee el .env de la raíz y el de backend/. Si una variable está en ambos, gana backend/.env.
    # hide_input_in_errors: si un valor no es válido, el error no muestra la clave ni el secreto.
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), extra="ignore", hide_input_in_errors=True
    )

    # Ejemplo: postgresql+psycopg://usuario:clave@localhost:5432/percha
    database_url: str

    # Secreto para firmar los JWT. Obligatorio, sin valor por defecto y de al menos 32 caracteres.
    # Genera uno con: python -c "import secrets; print(secrets.token_urlsafe(48))"
    jwt_secret: str = Field(min_length=32, repr=False)
    # Duración de la sesión en minutos (RN-01: 60 por defecto).
    jwt_expira_minutos: int = Field(default=60, ge=1)
    # Tasa de ITBMS en porcentaje (RN-12: 7.00 por defecto). Cada venta guarda la que usó (RN-13).
    itbms_pct: Decimal = Field(default=Decimal("7.00"), ge=0, le=100, decimal_places=2)

    # --- Asistente de IA (RN-26). Todo es opcional: sin Ollama o sin MCP el asistente da 503 y el
    # resto de la API sigue funcionando. ---
    # Dirección de Ollama (solo en tu equipo por defecto) y modelo.
    ollama_url: str = "http://localhost:11434"
    ollama_modelo: str = Field(default="qwen2.5:3b", min_length=1, max_length=100)
    # Conexión del MCP de solo lectura (`mcp_lector`). El backend solo se la pasa al proceso MCP;
    # nunca la usa él mismo. Sin ella el MCP no arranca y el asistente da 503.
    mcp_database_url: str | None = Field(default=None, repr=False)
    # Python de la venv de mcp_server. Por defecto: mcp_server/.venv de este repositorio.
    mcp_python: str | None = None
    # Límites del ciclo del agente: vueltas con el modelo, tiempo total de una pregunta (segundos)
    # y tamaño máximo (caracteres) de cada resultado de herramienta que ve el modelo.
    asistente_max_vueltas: int = Field(default=5, ge=1, le=10)
    asistente_tiempo_total_s: int = Field(default=180, ge=5, le=900)
    asistente_max_resultado: int = Field(default=2500, ge=500, le=20000)
    # Presupuesto TOTAL de caracteres de resultados por pregunta: con num_ctx 4096 el modelo no
    # cabe con más; subirlo sin subir num_ctx desplazaría datos sin aviso.
    asistente_presupuesto_resultados: int = Field(default=4000, ge=1000, le=40000)


@lru_cache
def get_settings() -> Settings:
    return Settings()
