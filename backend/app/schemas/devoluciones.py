"""Esquemas de M4: devoluciones (api.md, sección 7).

Una devolución no lleva costos (RN-09): solo montos de reembolso, iguales para ADM y VEN.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.compras import ARTICULOS_MAXIMO, Cantidad
from app.schemas.comun import DineroSalida, Entrada, FechaHoraSalida, IdEntrada, texto_obligatorio
from app.schemas.inventario import UsuarioResumen

# El movimiento `devolucion` lleva "Devolución #<id>: <motivo>" y su motivo admite 200 caracteres
# (RN-20): con 150 el texto completo siempre cabe, aun con un id de 10 dígitos.
MOTIVO_DEVOLUCION_MAXIMO = 150

# ---------- Entrada ----------


class ArticuloDevolucionCrear(Entrada):
    detalle_venta_id: IdEntrada
    cantidad: Cantidad


class DevolucionCrear(Entrada):
    venta_id: IdEntrada
    motivo: texto_obligatorio(MOTIVO_DEVOLUCION_MAXIMO)
    # Obligatorio y `true` (RN-16). `strict`: ni 1, ni "true".
    prendas_en_buen_estado: Annotated[bool, Field(strict=True)]
    articulos: Annotated[
        list[ArticuloDevolucionCrear], Field(min_length=1, max_length=ARTICULOS_MAXIMO)
    ]

    @field_validator("prendas_en_buen_estado")
    @classmethod
    def _solo_prendas_en_buen_estado(cls, valor: bool) -> bool:
        if not valor:
            raise ValueError("Solo se aceptan prendas en buen estado.")
        return valor

    @field_validator("articulos")
    @classmethod
    def _sin_articulos_repetidos(
        cls, articulos: list[ArticuloDevolucionCrear]
    ) -> list[ArticuloDevolucionCrear]:
        ids = [articulo.detalle_venta_id for articulo in articulos]
        if len(set(ids)) != len(ids):
            raise ValueError("Un artículo no puede repetirse en la misma devolución.")
        return articulos


# ---------- Salida ----------


class _Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ArticuloDevolucionSalida(_Salida):
    detalle_venta_id: int
    variante_id: int
    sku: str
    cantidad: int
    monto_base: DineroSalida


class DevolucionResumen(_Salida):
    """Fila del listado: sin los artículos (se piden con `GET /api/devoluciones/{id}`)."""

    id: int
    venta_id: int
    fecha: FechaHoraSalida
    usuario: UsuarioResumen
    motivo: str
    monto_base: DineroSalida
    monto_itbms: DineroSalida
    monto_reembolso: DineroSalida


class DevolucionDetalle(DevolucionResumen):
    articulos: list[ArticuloDevolucionSalida]
