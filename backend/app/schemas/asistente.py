"""Esquemas de M8 (api.md, sección 11)."""

from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from app.schemas.comun import sin_caracter_nulo


class ConsultaEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pregunta: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
        AfterValidator(sin_caracter_nulo),
    ]


class HerramientaUsada(BaseModel):
    nombre: str
    argumentos: dict[str, Any]
    # El dato real que devolvió el MCP (acotado). Es lo verificable; la `respuesta` la redacta el
    # modelo y no se comprueba contra estos datos.
    resultado: Any


class ConsultaSalida(BaseModel):
    respuesta: str
    herramientas_usadas: list[HerramientaUsada]
