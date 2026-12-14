import os

import pytest
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine

from app.database import get_engine
from app.main import app


class AjustesPrueba(BaseSettings):
    """Lee TEST_DATABASE_URL de la terminal o del archivo .env."""

    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    test_database_url: str | None = None


@pytest.fixture
def url_base_real() -> str:
    """URL de una PostgreSQL real. Local: se omite si falta. En CI: falla si falta."""
    url = AjustesPrueba().test_database_url
    if not url:
        if os.getenv("CI"):
            pytest.fail("En CI TEST_DATABASE_URL es obligatoria y no está definida.")
        pytest.skip("TEST_DATABASE_URL no está definida: se omite la prueba con PostgreSQL real.")
    return url


@pytest.fixture
def cliente():
    """Devuelve una función que crea un cliente de pruebas con la base indicada."""

    def crear(url: str) -> TestClient:
        motor = create_engine(url, connect_args={"connect_timeout": 2})
        app.dependency_overrides[get_engine] = lambda: motor
        return TestClient(app)

    yield crear
    app.dependency_overrides.clear()
