"""Esquemas de M6: ajustes y movimientos de inventario (api.md, sección 9)."""

from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)

from app.schemas.comun import ID_MAXIMO, FechaHoraSalida, IdEntrada, sin_caracter_nulo

MOTIVO_MAXIMO = 200

Motivo = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MOTIVO_MAXIMO),
    AfterValidator(sin_caracter_nulo),
]
# Opcionales a propósito: cuál de las dos se exige depende del `tipo` (ver `AjusteCrear`).
_CantidadAjuste = Annotated[int, Field(strict=True, ge=1, le=ID_MAXIMO)] | None
_StockContado = Annotated[int, Field(strict=True, ge=0, le=ID_MAXIMO)] | None


class AjusteCrear(BaseModel):
    """`dano` y `extravio` llevan `cantidad`; `conteo` lleva `stock_contado`. Nunca las dos."""

    model_config = ConfigDict(extra="forbid")

    variante_id: IdEntrada
    tipo: Literal["dano", "extravio", "conteo"]
    cantidad: _CantidadAjuste = Field(default=None, validate_default=True)
    stock_contado: _StockContado = Field(default=None, validate_default=True)
    motivo: Motivo

    @field_validator("cantidad", "stock_contado")
    @classmethod
    def _solo_el_campo_del_tipo(cls, valor: int | None, info: ValidationInfo) -> int | None:
        tipo = info.data.get("tipo")
        if tipo is None:  # el tipo ya falló: no se agrega otro error
            return valor
        corresponde = (info.field_name == "stock_contado") == (tipo == "conteo")
        if corresponde and valor is None:
            raise ValueError("Campo obligatorio.")
        if not corresponde and valor is not None:
            raise ValueError(f"No se usa en un ajuste de tipo {tipo}.")
        return valor


class _Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UsuarioResumen(_Salida):
    id: int
    nombre: str


class MovimientoSalida(_Salida):
    id: int
    fecha: FechaHoraSalida
    variante_id: int
    sku: str
    tipo: str
    cantidad: int
    stock_resultante: int
    motivo: str
    usuario: UsuarioResumen
    venta_id: int | None
    compra_id: int | None
    devolucion_id: int | None


class AjusteSalida(BaseModel):
    movimiento: MovimientoSalida
    stock: int
