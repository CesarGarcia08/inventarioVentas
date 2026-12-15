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


@lru_cache
def get_settings() -> Settings:
    return Settings()
