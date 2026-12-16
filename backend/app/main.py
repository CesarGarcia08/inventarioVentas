from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import (
    alertas,
    asistente,
    auth,
    categorias,
    compras,
    devoluciones,
    inventario,
    productos,
    promociones,
    proveedores,
    reportes,
    salud,
    variantes,
    vendedores,
    ventas,
)
from app.config import get_settings
from app.database import get_engine
from app.errores import registrar_manejadores
from app.seguridad import hash_falso
from app.services import alertas as alertas_servicio


@asynccontextmanager
async def al_iniciar(_: FastAPI) -> AsyncIterator[None]:
    get_settings()  # si falta una variable obligatoria, la API no arranca
    hash_falso()  # se calcula una vez aquí, para que el primer inicio de sesión no tarde más
    alertas_servicio.marcar_interrumpidas(get_engine())  # nunca impide arrancar
    yield
    alertas_servicio.cerrar()  # no espera la cola de envíos


def crear_app() -> FastAPI:
    app = FastAPI(title="Percha", lifespan=al_iniciar)
    registrar_manejadores(app)
    app.include_router(salud.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(vendedores.router, prefix="/api")
    app.include_router(categorias.router, prefix="/api")
    app.include_router(productos.router, prefix="/api")
    app.include_router(variantes.router, prefix="/api")
    app.include_router(inventario.router, prefix="/api")
    app.include_router(proveedores.router, prefix="/api")
    app.include_router(compras.router, prefix="/api")
    app.include_router(promociones.router, prefix="/api")
    app.include_router(ventas.router, prefix="/api")
    app.include_router(devoluciones.router, prefix="/api")
    app.include_router(reportes.router, prefix="/api")
    app.include_router(alertas.router, prefix="/api")
    app.include_router(asistente.router, prefix="/api")
    return app


app = crear_app()
