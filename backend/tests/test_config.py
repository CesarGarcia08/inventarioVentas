import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import crear_app

URL = "postgresql+psycopg://u@localhost/x_test"


def crear(**datos):
    # _env_file=None: ignora cualquier .env real y prueba solo lo que se pasa aquí.
    return Settings(_env_file=None, **datos)


def test_el_secreto_jwt_es_obligatorio(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        crear(database_url=URL)


def test_el_secreto_jwt_exige_largo_minimo(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        crear(database_url=URL, jwt_secret="corto")
    assert crear(database_url=URL, jwt_secret="a" * 32).jwt_secret == "a" * 32


def test_vencimiento_por_defecto_60_minutos_y_configurable(monkeypatch):
    monkeypatch.delenv("JWT_EXPIRA_MINUTOS", raising=False)
    assert crear(database_url=URL, jwt_secret="a" * 32).jwt_expira_minutos == 60
    assert (
        crear(database_url=URL, jwt_secret="a" * 32, jwt_expira_minutos=5).jwt_expira_minutos == 5
    )
    with pytest.raises(ValidationError):
        crear(database_url=URL, jwt_secret="a" * 32, jwt_expira_minutos=0)


def test_el_secreto_no_sale_en_el_repr():
    assert "a" * 32 not in repr(crear(database_url=URL, jwt_secret="a" * 32))


def test_el_error_de_configuracion_no_muestra_el_secreto(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError) as error:
        crear(database_url=URL, jwt_secret="secreto-corto")
    assert "secreto-corto" not in str(error.value)


def test_la_api_no_arranca_si_falta_configuracion(monkeypatch):
    def sin_configuracion():
        raise RuntimeError("falta JWT_SECRET")

    monkeypatch.setattr("app.main.get_settings", sin_configuracion)
    with pytest.raises(RuntimeError, match="falta JWT_SECRET"), TestClient(crear_app()):
        pass
