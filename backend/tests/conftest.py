import os
from pathlib import Path
from typing import Annotated

# Antes de importar la app: un secreto solo para las pruebas (la app lo exige).
# Las pruebas usan su propio motor; esta URL (puerto 1, nadie escucha) solo evita exigir un .env.
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://nadie@127.0.0.1:1/no_se_usa_test")
os.environ.setdefault("JWT_SECRET", "secreto-solo-para-pruebas-0123456789-abcdefghij")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi import APIRouter, Depends  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from pydantic_settings import BaseSettings, SettingsConfigDict  # noqa: E402
from sqlalchemy import create_engine, make_url, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import get_engine  # noqa: E402
from app.dependencias import requiere_rol  # noqa: E402
from app.main import app, crear_app  # noqa: E402
from app.models import Rol, Usuario  # noqa: E402
from app.seguridad import crear_token  # noqa: E402
from app.services.usuarios import crear_usuario  # noqa: E402

RAIZ_BACKEND = Path(__file__).resolve().parent.parent
PASSWORD_PRUEBA = "clave-de-prueba-123"


class AjustesPrueba(BaseSettings):
    """Lee TEST_DATABASE_URL de la terminal o del archivo .env."""

    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    test_database_url: str | None = None


@pytest.fixture
def url_base_real() -> str:
    """URL de una PostgreSQL real. Local: se omite si falta. En CI: falla si falta.

    Las pruebas borran datos y deshacen migraciones, así que solo se aceptan bases `*_test`.
    """
    url = AjustesPrueba().test_database_url
    if not url:
        if os.getenv("CI"):
            pytest.fail("En CI TEST_DATABASE_URL es obligatoria y no está definida.")
        pytest.skip("TEST_DATABASE_URL no está definida: se omite la prueba con PostgreSQL real.")
    nombre = make_url(url).database or ""
    if not nombre.endswith("_test"):
        pytest.fail(f"TEST_DATABASE_URL debe apuntar a una base *_test (es '{nombre}').")
    return url


def config_alembic(url: str) -> Config:
    config = Config()  # sin alembic.ini: así no se reconfigura el logging de pytest
    config.set_main_option("script_location", str(RAIZ_BACKEND / "migrations"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def _migrada() -> dict:
    return {}


@pytest.fixture
def motor(url_base_real, _migrada):
    """Motor de la base de pruebas con el esquema al día y la tabla usuarios vacía."""
    if "listo" not in _migrada:
        config = config_alembic(url_base_real)
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        _migrada["listo"] = True
    motor = create_engine(url_base_real, connect_args={"connect_timeout": 2})
    with motor.begin() as conexion:
        conexion.execute(text("TRUNCATE usuarios RESTART IDENTITY"))
    yield motor
    motor.dispose()


@pytest.fixture
def cliente():
    """Devuelve una función que crea un cliente de pruebas con la base indicada."""

    def crear(url: str) -> TestClient:
        motor = create_engine(url, connect_args={"connect_timeout": 2})
        app.dependency_overrides[get_engine] = lambda: motor
        return TestClient(app)

    yield crear
    app.dependency_overrides.clear()


# Rutas que solo existen en las pruebas: todavía no hay rutas de administrador reales (CA-M1-05).
_rutas_prueba = APIRouter(prefix="/api/prueba")


@_rutas_prueba.get("/solo-admin")
def solo_admin(usuario: Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR))]) -> dict:
    return {"id": usuario.id}


@_rutas_prueba.get("/cualquier-rol")
def cualquier_rol(
    usuario: Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR, Rol.VENDEDOR))],
) -> dict:
    return {"id": usuario.id}


@_rutas_prueba.get("/falla")
def falla() -> dict:
    raise RuntimeError("detalle-interno-secreto")


@pytest.fixture
def api(motor):
    """Cliente de una app nueva (con las rutas de prueba) conectada a la base de pruebas."""
    app_prueba = crear_app()
    app_prueba.include_router(_rutas_prueba)
    app_prueba.dependency_overrides[get_engine] = lambda: motor
    # raise_server_exceptions=False: un error inesperado se ve como un 500 real.
    return TestClient(app_prueba, raise_server_exceptions=False)


@pytest.fixture
def nuevo_usuario(motor):
    """Crea un usuario en la base de pruebas y lo devuelve."""

    def crear(
        email="ana@x.com", rol=Rol.VENDEDOR.value, nombre="Ana Pérez", password=PASSWORD_PRUEBA
    ):
        with Session(motor, expire_on_commit=False) as sesion:
            return crear_usuario(sesion, nombre, email, rol, password)

    return crear


@pytest.fixture
def cabecera():
    """Devuelve el encabezado Authorization con un token válido para el usuario."""

    def crear(usuario: Usuario) -> dict[str, str]:
        return {"Authorization": f"Bearer {crear_token(usuario.id)}"}

    return crear
