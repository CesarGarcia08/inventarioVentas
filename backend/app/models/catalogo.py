"""Tablas `categorias`, `productos` y `variantes` (data-model.md, M2)."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Categoria(Base):
    __tablename__ = "categorias"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))


# El nombre es único sin distinguir mayúsculas.
Index("uq_categorias_nombre_minuscula", func.lower(Categoria.nombre), unique=True)


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(150))
    descripcion: Mapped[str | None] = mapped_column(Text)
    categoria_id: Mapped[int] = mapped_column(
        ForeignKey("categorias.id", ondelete="RESTRICT"), index=True
    )
    precio_costo: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    precio_venta: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    activo: Mapped[bool] = mapped_column(server_default=text("true"))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    categoria: Mapped[Categoria] = relationship()
    variantes: Mapped[list["Variante"]] = relationship(
        back_populates="producto", order_by="Variante.id"
    )

    __table_args__ = (
        CheckConstraint("precio_costo >= 0", name="precio_costo_no_negativo"),
        CheckConstraint("precio_venta > 0", name="precio_venta_positivo"),
        CheckConstraint("precio_venta >= precio_costo", name="precio_venta_mayor_o_igual_costo"),
    )


class Variante(Base):
    __tablename__ = "variantes"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    producto_id: Mapped[int] = mapped_column(ForeignKey("productos.id", ondelete="RESTRICT"))
    sku: Mapped[str] = mapped_column(String(40))
    talla: Mapped[str] = mapped_column(String(20))
    color: Mapped[str] = mapped_column(String(30))
    # El stock solo cambia con movimientos de inventario (RN-20, issue #5): aquí nace en 0.
    stock: Mapped[int] = mapped_column(server_default=text("0"))
    stock_minimo: Mapped[int] = mapped_column(server_default=text("0"))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    producto: Mapped[Producto] = relationship(back_populates="variantes")

    __table_args__ = (
        UniqueConstraint("sku"),
        CheckConstraint("stock >= 0", name="stock_no_negativo"),
        CheckConstraint("stock_minimo >= 0", name="stock_minimo_no_negativo"),
    )

    # La variante no guarda precios ni categoría: se leen del producto.
    @property
    def categoria(self) -> Categoria:
        return self.producto.categoria

    @property
    def precio_venta(self) -> Decimal:
        return self.producto.precio_venta

    @property
    def precio_costo(self) -> Decimal:
        return self.producto.precio_costo


# La combinación producto + talla + color es única sin distinguir mayúsculas (RN-05).
Index(
    "uq_variantes_producto_talla_color_minuscula",
    Variante.producto_id,
    func.lower(Variante.talla),
    func.lower(Variante.color),
    unique=True,
)
