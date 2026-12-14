"""Importar aquí cada modelo para que Alembic y Base.metadata los conozcan."""

from app.models.base import Base
from app.models.catalogo import Categoria, Producto, Variante
from app.models.usuario import Rol, Usuario

__all__ = ["Base", "Categoria", "Producto", "Rol", "Usuario", "Variante"]
