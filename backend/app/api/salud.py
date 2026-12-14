"""Ruta de salud: informa si la API y PostgreSQL responden."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.database import get_engine

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/salud")
def salud(response: Response, engine: Annotated[Engine, Depends(get_engine)]) -> dict[str, str]:
    try:
        with engine.connect() as conexion:
            conexion.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # El detalle va solo al registro del servidor. La respuesta no incluye
        # la URL, la contraseña ni el mensaje original del error.
        logger.exception("No se pudo consultar PostgreSQL")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"estado": "degradado", "base_de_datos": "no_disponible"}
    return {"estado": "ok", "base_de_datos": "disponible"}
