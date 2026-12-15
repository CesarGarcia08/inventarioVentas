"""Tablas `proveedores`, `compras` y `detalle_compra` (data-model.md, M3)."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.catalogo import Variante
from app.models.usuario import Usuario


class Proveedor(Base):
    __tablename__ = "proveedores"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(150))
    contacto: Mapped[str | None] = mapped_column(String(100))
    telefono: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(255))
    activo: Mapped[bool] = mapped_column(server_default=text("true"))


class Compra(Base):
    __tablename__ = "compras"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    proveedor_id: Mapped[int] = mapped_column(
        ForeignKey("proveedores.id", ondelete="RESTRICT"), index=True
    )
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"))
    fecha: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    numero_documento: Mapped[str | None] = mapped_column(String(50))
    notas: Mapped[str | None] = mapped_column(Text)
    # Igual a la suma de `cantidad * costo_unitario` del detalle: lo calcula el servicio.
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    proveedor: Mapped[Proveedor] = relationship()
    usuario: Mapped[Usuario] = relationship()
    articulos: Mapped[list["DetalleCompra"]] = relationship(
        back_populates="compra", order_by="DetalleCompra.id"
    )

    __table_args__ = (CheckConstraint("total >= 0", name="total_no_negativo"),)


class DetalleCompra(Base):
    __tablename__ = "detalle_compra"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    compra_id: Mapped[int] = mapped_column(ForeignKey("compras.id", ondelete="RESTRICT"))
    variante_id: Mapped[int] = mapped_column(
        ForeignKey("variantes.id", ondelete="RESTRICT"), index=True
    )
    cantidad: Mapped[int]
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    compra: Mapped[Compra] = relationship(back_populates="articulos")
    variante: Mapped[Variante] = relationship()

    __table_args__ = (
        UniqueConstraint("compra_id", "variante_id"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("costo_unitario >= 0", name="costo_unitario_no_negativo"),
    )

    @property
    def sku(self) -> str:
        return self.variante.sku
