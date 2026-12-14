"""Configuración leída de variables de entorno (o del archivo .env)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Lee el .env de la raíz y el de backend/. Si una variable está en ambos, gana backend/.env.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    # Ejemplo: postgresql+psycopg://usuario:clave@localhost:5432/percha
    database_url: str


@lru_cache
def get_settings() -> Settings:
    return Settings()
