"""Configuración del servidor: variable propia, sin respaldo en DATABASE_URL, sin credenciales."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from percha_mcp import config

RAIZ_MCP = Path(__file__).resolve().parent.parent
SECRETO = "clave-que-no-debe-verse-9876"


@pytest.fixture(autouse=True)
def sin_archivo_env(monkeypatch):
    """Ignora los .env reales: estas pruebas controlan solo el entorno."""
    monkeypatch.setitem(config.Ajustes.model_config, "env_file", None)


def test_sin_variable_el_error_es_claro_y_no_muestra_credenciales(monkeypatch):
    monkeypatch.delenv("MCP_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", f"postgresql+psycopg://percha:{SECRETO}@localhost/percha")
    with pytest.raises(config.ErrorConfiguracion) as error:
        config.leer_url_conexion()
    mensaje = str(error.value)
    assert "MCP_DATABASE_URL" in mensaje
    assert SECRETO not in mensaje and "percha:" not in mensaje


def test_nunca_cae_a_database_url(monkeypatch):
    monkeypatch.delenv("MCP_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", f"postgresql+psycopg://percha:{SECRETO}@localhost/percha")
    with pytest.raises(config.ErrorConfiguracion):
        config.leer_url_conexion()


def test_variable_vacia_cuenta_como_faltante(monkeypatch):
    monkeypatch.setenv("MCP_DATABASE_URL", "   ")
    with pytest.raises(config.ErrorConfiguracion, match="MCP_DATABASE_URL"):
        config.leer_url_conexion()


@pytest.mark.parametrize("url", [f"esto no es una url {SECRETO}", f"sqlite:///{SECRETO}.db"])
def test_url_invalida_no_filtra_el_valor(monkeypatch, url):
    monkeypatch.setenv("MCP_DATABASE_URL", url)
    with pytest.raises(config.ErrorConfiguracion) as error:
        config.leer_url_conexion()
    assert SECRETO not in str(error.value)


def test_url_valida(monkeypatch):
    url = "postgresql+psycopg://mcp_lector:clave@localhost:5432/percha"
    monkeypatch.setenv("MCP_DATABASE_URL", url)
    assert config.leer_url_conexion() == url


def test_el_servidor_no_carga_la_conexion_del_backend():
    """Solo se lee `MCP_DATABASE_URL`; ni el servidor ni los reportes cargan `app.database`."""
    assert set(config.Ajustes.model_fields) == {"mcp_database_url"}
    codigo = (
        "import sys, percha_mcp.servidor, percha_mcp.consultas;"
        "malos = {'app.database', 'app.config'} & set(sys.modules);"
        "sys.exit(f'cargados: {malos}' if malos else 0)"
    )
    resultado = subprocess.run(
        [sys.executable, "-c", codigo],
        cwd=RAIZ_MCP,
        capture_output=True,
        text=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )
    assert resultado.returncode == 0, resultado.stderr


def test_arranque_sin_variable_sale_con_error_en_stderr_y_nada_en_stdout():
    entorno = {k: v for k, v in os.environ.items() if k != "MCP_DATABASE_URL"}
    entorno["MCP_DATABASE_URL"] = ""
    entorno["DATABASE_URL"] = f"postgresql+psycopg://percha:{SECRETO}@localhost/percha"
    resultado = subprocess.run(
        [sys.executable, "-m", "percha_mcp"],
        cwd=RAIZ_MCP,
        env=entorno,
        capture_output=True,
        text=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )
    assert resultado.returncode == 2
    assert resultado.stdout == ""
    assert "MCP_DATABASE_URL" in resultado.stderr
    assert SECRETO not in resultado.stderr
