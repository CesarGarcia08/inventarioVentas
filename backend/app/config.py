"""Configuración leída de variables de entorno (o del archivo .env)."""

from decimal import Decimal
from functools import lru_cache

from pydantic import Field, SecretStr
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

    # Webhook de n8n para las alertas de stock bajo (RN-23). Sin URL, la alerta queda `fallida`
    # con un motivo claro y todo lo demás funciona.
    # Ejemplo: http://localhost:5678/webhook/percha-stock-bajo
    n8n_webhook_url: str | None = None
    # Secreto compartido opcional: se envía en la cabecera `X-Percha-Secreto`.
    n8n_webhook_secreto: SecretStr | None = Field(default=None, repr=False)
    # Tiempo límite del envío, en segundos (corto: no debe colgar nada).
    n8n_timeout_segundos: float = Field(default=3.0, gt=0, le=30)


@lru_cache
def get_settings() -> Settings:
    return Settings()
