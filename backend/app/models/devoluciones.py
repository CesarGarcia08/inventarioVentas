"""Tablas `devoluciones` y `detalle_devolucion` (data-model.md, M4 y M6)."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    select,
)
from sqlalchemy.orm import Mapped, column_property, mapped_column, relationship

from app.models.base import Base
from app.models.inventario import MOTIVO_NO_VACIO
from app.models.usuario import Usuario
from app.models.ventas import DetalleVenta, Venta


class Devolucion(Base):
    __tablename__ = "devoluciones"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    venta_id: Mapped[int] = mapped_column(ForeignKey("ventas.id", ondelete="RESTRICT"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"))
    fecha: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    motivo: Mapped[str] = mapped_column(Text)
    # Los calcula el servicio (RN-15) con los valores congelados de la venta; la base los verifica.
    monto_base: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    monto_itbms: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    monto_reembolso: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    venta: Mapped[Venta] = relationship()
    usuario: Mapped[Usuario] = relationship()
    articulos: Mapped[list["DetalleDevolucion"]] = relationship(
        back_populates="devolucion", order_by="DetalleDevolucion.id"
    )

    __table_args__ = (
        CheckConstraint(MOTIVO_NO_VACIO, name="motivo_no_vacio"),
        CheckConstraint("monto_base >= 0", name="monto_base_no_negativo"),
        CheckConstraint("monto_itbms >= 0", name="monto_itbms_no_negativo"),
        CheckConstraint("monto_reembolso = monto_base + monto_itbms", name="reembolso_exacto"),
    )


class DetalleDevolucion(Base):
    __tablename__ = "detalle_devolucion"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    devolucion_id: Mapped[int] = mapped_column(ForeignKey("devoluciones.id", ondelete="RESTRICT"))
    detalle_venta_id: Mapped[int] = mapped_column(
        ForeignKey("detalle_venta.id", ondelete="RESTRICT"), index=True
    )
    cantidad: Mapped[int]
    monto_base: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    devolucion: Mapped[Devolucion] = relationship(back_populates="articulos")
    detalle_venta: Mapped[DetalleVenta] = relationship()

    __table_args__ = (
        UniqueConstraint("devolucion_id", "detalle_venta_id"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("monto_base >= 0", name="monto_base_no_negativo"),
    )

    # La variante y el SKU se leen de la línea de venta (no se copian).
    @property
    def variante_id(self) -> int:
        return self.detalle_venta.variante_id

    @property
    def sku(self) -> str:
        return self.detalle_venta.variante.sku


# Unidades ya devueltas de cada línea de venta (RN-15), calculadas en la misma consulta que la
# línea: así el detalle de una venta no hace una consulta por artículo. Se declara aquí porque
# `detalle_devolucion` se define después de `detalle_venta`.
DetalleVenta.cantidad_devuelta = column_property(
    select(func.coalesce(func.sum(DetalleDevolucion.cantidad), 0))
    .where(DetalleDevolucion.detalle_venta_id == DetalleVenta.id)
    .correlate_except(DetalleDevolucion)
    .scalar_subquery(),
    deferred=False,
)
