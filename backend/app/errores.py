"""Formato de error global de la API (api.md, sección 1) y sus manejadores."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class ErrorApi(Exception):
    """Error esperado: lo lanzan los servicios y dependencias, y siempre sale con este formato."""

    def __init__(
        self,
        status: int,
        codigo: str,
        mensaje: str,
        detalle: Any = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(mensaje)
        self.status = status
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalle = detalle
        self.headers = headers


def respuesta_error(
    status: int,
    codigo: str,
    mensaje: str,
    detalle: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    cuerpo = {"error": {"codigo": codigo, "mensaje": mensaje, "detalle": detalle}}
    return JSONResponse(cuerpo, status_code=status, headers=headers)


# Mensajes de validación en español. Nunca se copia el valor enviado (puede ser una contraseña).
_PROBLEMAS = {
    "missing": "Campo obligatorio.",
    "extra_forbidden": "Campo no permitido.",
    "string_too_short": "Texto demasiado corto.",
    "string_too_long": "Texto demasiado largo.",
    "string_type": "Debe ser un texto.",
    "int_type": "Debe ser un número entero.",
    "int_parsing": "Debe ser un número entero.",
    "bool_type": "Debe ser verdadero o falso.",
    "bool_parsing": "Debe ser verdadero o falso.",
    "greater_than": "Valor fuera del rango permitido.",
    "greater_than_equal": "Valor fuera del rango permitido.",
    "less_than_equal": "Valor fuera del rango permitido.",
    "json_invalid": "El cuerpo no es un JSON válido.",
}


def no_encontrado(recurso: str, id: int) -> ErrorApi:
    """404 con `detalle` que indica qué recurso falta."""
    return ErrorApi(404, "NO_ENCONTRADO", "El recurso no existe.", {"recurso": recurso, "id": id})


def _problema(problema: dict) -> str:
    # Los ValueError de nuestros validadores traen un mensaje propio en español (sin lo enviado).
    if problema["type"] == "value_error":
        return str(problema["ctx"]["error"])
    return _PROBLEMAS.get(problema["type"], "Valor inválido.")


def _manejar_error_api(_: Request, error: ErrorApi) -> JSONResponse:
    return respuesta_error(error.status, error.codigo, error.mensaje, error.detalle, error.headers)


def _manejar_validacion(_: Request, error: RequestValidationError) -> JSONResponse:
    detalle = [
        {
            # loc empieza por "body", "query", etc.; se muestra solo el nombre del campo.
            "campo": ".".join(str(parte) for parte in problema["loc"][1:]) or problema["loc"][0],
            "problema": _problema(problema),
        }
        for problema in error.errors()
    ]
    return respuesta_error(422, "VALIDACION_FALLIDA", "Los datos enviados no son válidos.", detalle)


def _manejar_http(_: Request, error: StarletteHTTPException) -> JSONResponse:
    if error.status_code == 404:
        return respuesta_error(404, "NO_ENCONTRADO", "El recurso no existe.")
    if error.status_code == 405:
        return respuesta_error(
            405, "METODO_NO_PERMITIDO", "Método no permitido.", headers=error.headers
        )
    return respuesta_error(error.status_code, "ERROR_HTTP", "No se pudo atender la solicitud.")


def _manejar_inesperado(request: Request, error: Exception) -> JSONResponse:
    # El detalle va solo al registro del servidor, nunca a la respuesta.
    logger.error("Error inesperado en %s %s", request.method, request.url.path, exc_info=error)
    return respuesta_error(500, "ERROR_INTERNO", "Ocurrió un error inesperado.")


def registrar_manejadores(app: FastAPI) -> None:
    app.add_exception_handler(ErrorApi, _manejar_error_api)
    app.add_exception_handler(RequestValidationError, _manejar_validacion)
    app.add_exception_handler(StarletteHTTPException, _manejar_http)
    app.add_exception_handler(Exception, _manejar_inesperado)
