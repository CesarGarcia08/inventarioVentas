"""Importar aquí cada modelo para que Alembic y Base.metadata los conozcan."""

from app.models.alertas import AlertaStock
from app.models.base import Base
from app.models.catalogo import Categoria, Producto, Variante
from app.models.compras import Compra, DetalleCompra, Proveedor
from app.models.devoluciones import DetalleDevolucion, Devolucion
from app.models.inventario import MovimientoInventario, TipoMovimiento
from app.models.promociones import Promocion
from app.models.usuario import Rol, Usuario
from app.models.ventas import DetalleVenta, Venta

__all__ = [
    "AlertaStock",
    "Base",
    "Categoria",
    "Compra",
    "DetalleCompra",
    "DetalleDevolucion",
    "DetalleVenta",
    "Devolucion",
    "MovimientoInventario",
    "Producto",
    "Promocion",
    "Proveedor",
    "Rol",
    "TipoMovimiento",
    "Usuario",
    "Variante",
    "Venta",
]
