"""Importar aquí cada modelo para que Alembic y Base.metadata los conozcan."""

from app.models.base import Base
from app.models.catalogo import Categoria, Producto, Variante
from app.models.compras import Compra, DetalleCompra, Proveedor
from app.models.inventario import MovimientoInventario, TipoMovimiento
from app.models.usuario import Rol, Usuario

__all__ = [
    "Base",
    "Categoria",
    "Compra",
    "DetalleCompra",
    "MovimientoInventario",
    "Producto",
    "Proveedor",
    "Rol",
    "TipoMovimiento",
    "Usuario",
    "Variante",
]
