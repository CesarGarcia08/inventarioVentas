"""Esquemas de M4: ventas (api.md, sección 7).

El vendedor nunca recibe `costo_unitario` ni `descuento_limitado` (RN-09): sus respuestas se arman
con esquemas que no tienen esos campos (la clave no existe), no se quitan después.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.compras import ARTICULOS_MAXIMO, Cantidad, Notas
from app.schemas.comun import DineroSalida, Entrada, FechaHoraSalida, IdEntrada
from app.schemas.inventario import UsuarioResumen

# ---------- Entrada ----------


class ArticuloVentaCrear(Entrada):
    """Solo variante y cantidad: cualquier otro campo (`precio`, `descuento`...) da 422 (RN-14)."""

    variante_id: IdEntrada
    cantidad: Cantidad


class VentaCrear(Entrada):
    articulos: Annotated[list[ArticuloVentaCrear], Field(min_length=1, max_length=ARTICULOS_MAXIMO)]
    notas: Notas = None

    @field_validator("articulos")
    @classmethod
    def _sin_variantes_repetidas(
        cls, articulos: list[ArticuloVentaCrear]
    ) -> list[ArticuloVentaCrear]:
        ids = [articulo.variante_id for articulo in articulos]
        if len(set(ids)) != len(ids):
            raise ValueError("Una variante no puede repetirse en la misma venta.")
        return articulos


# ---------- Salida ----------


class _Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PromocionResumen(_Salida):
    id: int
    nombre: str
    descuento_pct: DineroSalida


class ArticuloCalculadoVendedor(_Salida):
    """Artículo sin `id`: lo que devuelve `POST /api/ventas/calcular` (todavía no se guarda)."""

    variante_id: int
    sku: str
    producto: str
    talla: str
    color: str
    cantidad: int
    precio_unitario: DineroSalida
    promocion: PromocionResumen | None
    descuento_pct: DineroSalida
    descuento_monto: DineroSalida
    cantidad_devuelta: int
    importe_bruto: DineroSalida
    importe_neto: DineroSalida


class ArticuloCalculadoAdmin(ArticuloCalculadoVendedor):
    costo_unitario: DineroSalida
    descuento_limitado: bool


class ArticuloVentaVendedor(ArticuloCalculadoVendedor):
    id: int


class ArticuloVentaAdmin(ArticuloCalculadoAdmin):
    id: int


class _Totales(_Salida):
    usuario: UsuarioResumen
    subtotal: DineroSalida
    descuento_total: DineroSalida
    base_imponible: DineroSalida
    itbms_pct: DineroSalida
    itbms: DineroSalida
    total: DineroSalida
    notas: str | None


class VentaCalculadaVendedor(_Totales):
    articulos: list[ArticuloCalculadoVendedor]


class VentaCalculadaAdmin(_Totales):
    articulos: list[ArticuloCalculadoAdmin]


class VentaResumen(_Totales):
    """Fila del listado: sin los artículos (se piden con `GET /api/ventas/{id}`) ni costos."""

    id: int
    fecha: FechaHoraSalida


class VentaDetalleVendedor(VentaResumen):
    articulos: list[ArticuloVentaVendedor]


class VentaDetalleAdmin(VentaResumen):
    articulos: list[ArticuloVentaAdmin]


def salida_calculo(venta, es_admin: bool) -> BaseModel:
    return (VentaCalculadaAdmin if es_admin else VentaCalculadaVendedor).model_validate(venta)


def salida_detalle(venta, es_admin: bool) -> BaseModel:
    return (VentaDetalleAdmin if es_admin else VentaDetalleVendedor).model_validate(venta)
