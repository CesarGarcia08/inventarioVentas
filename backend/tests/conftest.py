import os
from datetime import UTC, date, datetime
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

from app import reloj as reloj_app  # noqa: E402
from app.database import get_engine  # noqa: E402
from app.dependencias import requiere_rol  # noqa: E402
from app.main import app, crear_app  # noqa: E402
from app.models import Rol, Usuario  # noqa: E402
from app.seguridad import crear_token  # noqa: E402
from app.services import alertas  # noqa: E402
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
    """Motor de la base de pruebas con el esquema al día y todas las tablas vacías."""
    if "listo" not in _migrada:
        config = config_alembic(url_base_real)
        command.downgrade(config, "base")
        command.upgrade(config, "head")
        _migrada["listo"] = True
    motor = create_engine(url_base_real, connect_args={"connect_timeout": 2})
    with motor.begin() as conexion:
        # CASCADE: las tablas de los próximos issues que apunten a estas también quedan vacías.
        conexion.execute(
            text(
                "TRUNCATE usuarios, categorias, productos, variantes, movimientos_inventario, "
                "proveedores, compras, detalle_compra, ventas, detalle_venta, promociones, "
                "devoluciones, detalle_devolucion, alertas_stock "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield motor
    alertas.esperar_envios()  # ningún hilo de envío sigue usando la base al limpiarla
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


@pytest.fixture
def admin(nuevo_usuario, cabecera) -> dict[str, str]:
    """Encabezado de un administrador."""
    return cabecera(nuevo_usuario("admin@x.com", Rol.ADMINISTRADOR.value, "Admin"))


@pytest.fixture
def vendedor(nuevo_usuario, cabecera) -> dict[str, str]:
    """Encabezado de un vendedor."""
    return cabecera(nuevo_usuario("vende@x.com", Rol.VENDEDOR.value, "Vendedor"))


@pytest.fixture
def crear_categoria(api, admin):
    def crear(nombre="Jeans") -> dict:
        respuesta = api.post("/api/categorias", json={"nombre": nombre}, headers=admin)
        assert respuesta.status_code == 201, respuesta.text
        return respuesta.json()

    return crear


@pytest.fixture
def crear_producto(api, admin, crear_categoria):
    """Crea un producto (y su categoría `Jeans` si no se indica otra) con la API."""

    def crear(nombre="Jean slim", categoria_id=None, costo="22.00", venta="45.50", **extra) -> dict:
        if categoria_id is None:
            existentes = {
                c["nombre"]: c["id"] for c in api.get("/api/categorias", headers=admin).json()
            }
            categoria_id = existentes.get("Jeans") or crear_categoria("Jeans")["id"]
        cuerpo = {
            "nombre": nombre,
            "categoria_id": categoria_id,
            "precio_costo": costo,
            "precio_venta": venta,
            **extra,
        }
        respuesta = api.post("/api/productos", json=cuerpo, headers=admin)
        assert respuesta.status_code == 201, respuesta.text
        return respuesta.json()

    return crear


@pytest.fixture
def crear_variante(api, admin):
    def crear(producto_id, sku="JEAN-32-NEG", talla="32", color="negro", **extra) -> dict:
        cuerpo = {"sku": sku, "talla": talla, "color": color, **extra}
        respuesta = api.post(f"/api/productos/{producto_id}/variantes", json=cuerpo, headers=admin)
        assert respuesta.status_code == 201, respuesta.text
        return respuesta.json()

    return crear


@pytest.fixture
def tienda(api, admin, crear_producto, crear_variante, crear_categoria):
    """Variante 1: Camiseta M azul (costo 9.00, venta 20.00, stock 5).
    Variante 2: Jean slim 32 negro (costo 22.00, venta 45.50, stock 3). Usuario 1: administrador."""
    camisetas = crear_categoria("Camisetas")
    camiseta = crear_producto("Camiseta", categoria_id=camisetas["id"], costo="9.00", venta="20.00")
    jean = crear_producto("Jean slim", costo="22.00", venta="45.50")
    crear_variante(camiseta["id"], sku="CAM-M-AZU", talla="M", color="azul", stock_inicial=5)
    crear_variante(jean["id"], sku="JEAN-32-NEG", talla="32", color="negro", stock_inicial=3)
    return {"camiseta": camiseta, "jean": jean}


def verificar_stock_igual_a_movimientos(motor) -> None:
    """Invariante de RN-20 (data-model.md): `stock = SUM(movimientos)` en cada variante.

    También revisa que el `stock_resultante` de cada movimiento sea la suma acumulada hasta él.
    """
    with motor.connect() as conexion:
        distintas = conexion.execute(
            text(
                "SELECT v.id FROM variantes v LEFT JOIN movimientos_inventario m "
                "ON m.variante_id = v.id GROUP BY v.id, v.stock "
                "HAVING v.stock <> COALESCE(SUM(m.cantidad), 0)"
            )
        ).all()
        mal_acumulados = conexion.execute(
            text(
                "SELECT id FROM (SELECT id, stock_resultante, SUM(cantidad) OVER "
                "(PARTITION BY variante_id ORDER BY id) AS acumulado "
                "FROM movimientos_inventario) t WHERE stock_resultante <> acumulado"
            )
        ).all()
    assert distintas == [], f"variantes con stock distinto de la suma: {distintas}"
    assert mal_acumulados == [], f"movimientos con stock_resultante mal calculado: {mal_acumulados}"


# ---------- n8n falso: ninguna prueba envía un webhook real (RN-23) ----------


class N8nFalso:
    """Sustituye el envío HTTP del webhook. Guarda cada carga recibida.

    `apagado = True` simula n8n apagado; `espera` (un `threading.Event`) detiene el envío hasta que
    la prueba lo libere, para comprobar que la solicitud no espera a n8n.
    """

    def __init__(self) -> None:
        self.cargas: list[dict] = []
        self.secretos: list[str | None] = []
        self.apagado = False
        self.espera = None

    def publicar(self, url, carga, secreto, timeout) -> None:
        if self.espera is not None:
            assert self.espera.wait(10), "la prueba no liberó el envío"
        if self.apagado:
            raise alertas.ErrorWebhook("no se pudo conectar con n8n", corte=True)
        self.cargas.append(carga)
        self.secretos.append(secreto)


@pytest.fixture(autouse=True)
def n8n(monkeypatch):
    """Autouse: el envío real (`alertas.publicar`) queda sustituido en TODAS las pruebas.

    Aunque el `.env` del equipo tenga `N8N_WEBHOOK_URL`, la configuración también se sustituye.
    """
    falso = N8nFalso()
    monkeypatch.setattr(alertas, "publicar", falso.publicar)
    monkeypatch.setattr(
        alertas,
        "configuracion",
        lambda: alertas.ConfigWebhook("http://n8n.prueba.invalid/webhook/x", None, 1.0),
    )
    yield falso
    if falso.espera is not None:
        falso.espera.set()
    alertas.esperar_envios()


# ---------- Reloj inyectable (RN-17) ----------

# Mediodía en Panamá del 14/12/2026: el "hoy" de las pruebas, salvo que cambien el reloj.
HOY_PRUEBAS = datetime(2026, 12, 14, 17, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def reloj(monkeypatch):
    """Fija el reloj de la app; devuelve una función para moverlo.

    `reloj("2026-12-20")` pone el mediodía de ese día en Panamá; `reloj(datetime_con_zona)` pone
    ese instante exacto (sirve para las 23:59 y las 00:00 de Panamá frente a UTC).
    """

    def fijar(cuando: str | date | datetime) -> None:
        if isinstance(cuando, str):
            cuando = date.fromisoformat(cuando)
        if not isinstance(cuando, datetime):
            cuando = datetime(cuando.year, cuando.month, cuando.day, 17, 0, tzinfo=UTC)
        assert cuando.tzinfo is not None
        monkeypatch.setattr(reloj_app, "ahora", lambda: cuando)

    fijar(HOY_PRUEBAS)
    return fijar


@pytest.fixture
def crear_promocion(api, admin):
    """Crea una promoción real con la API (vigente en las pruebas por defecto)."""

    def crear(
        nombre="Promo",
        pct="10.00",
        inicio="2026-12-01",
        fin="2026-12-31",
        categoria_id=None,
        **extra,
    ) -> dict:
        cuerpo = {
            "nombre": nombre,
            "descuento_pct": pct,
            "fecha_inicio": inicio,
            "fecha_fin": fin,
            **({"categoria_id": categoria_id} if categoria_id is not None else {}),
            **extra,
        }
        respuesta = api.post("/api/promociones", json=cuerpo, headers=admin)
        assert respuesta.status_code == 201, respuesta.text
        return respuesta.json()

    return crear
