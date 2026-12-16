"""Esquemas de M7: reportes (api.md, sección 10). Solo el administrador (RN-02, RN-24)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.comun import DineroSalida


class _Salida(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DiaVentas(_Salida):
    fecha: date
    num_ventas: int
    ventas_total: DineroSalida
    devoluciones_total: DineroSalida
    neto: DineroSalida


class TotalesVentas(_Salida):
    num_ventas: int
    ventas_total: DineroSalida
    devoluciones_total: DineroSalida
    neto: DineroSalida


class VentasPorDia(_Salida):
    desde: date
    hasta: date
    dias: list[DiaVentas]
    totales: TotalesVentas


class CategoriaResumen(_Salida):
    id: int
    nombre: str


class MasVendidosTalla(_Salida):
    clave: str
    unidades: int


class MasVendidosProducto(_Salida):
    clave: str
    producto_id: int
    unidades: int


class MasVendidosPorProducto(_Salida):
    agrupar_por: Literal["producto"]
    desde: date
    hasta: date
    categoria: CategoriaResumen | None
    items: list[MasVendidosProducto]


class MasVendidosPorTalla(_Salida):
    agrupar_por: Literal["talla"]
    desde: date
    hasta: date
    categoria: CategoriaResumen | None
    items: list[MasVendidosTalla]


def salida_mas_vendidos(datos) -> MasVendidosPorProducto | MasVendidosPorTalla:
    """El esquema según `agrupar_por`: así cada elemento lleva solo sus campos."""
    esquema = MasVendidosPorProducto if datos.agrupar_por == "producto" else MasVendidosPorTalla
    return esquema.model_validate(datos)


class ValorInventario(_Salida):
    valor_costo: DineroSalida
    valor_venta: DineroSalida
    unidades: int
    variantes: int


class GananciaProducto(_Salida):
    producto_id: int
    producto: str
    unidades: int
    ingresos: DineroSalida
    costo: DineroSalida
    ganancia: DineroSalida


class TotalesGanancia(_Salida):
    ingresos: DineroSalida
    costo: DineroSalida
    ganancia: DineroSalida


class Ganancia(_Salida):
    desde: date
    hasta: date
    totales: TotalesGanancia
    productos: list[GananciaProducto]
