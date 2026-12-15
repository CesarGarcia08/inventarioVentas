"""Tablas `ventas` y `detalle_venta` (data-model.md, M4)."""

from datetime import datetime
from decimal import Decimal
from typing import NamedTuple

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


class PromocionCongelada(NamedTuple):
    id: int
    nombre: str
    descuento_pct: Decimal


class Venta(Base):
    __tablename__ = "ventas"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"))
    fecha: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    # Valores congelados al vender (RN-13): los calcula el servicio (RN-12) y la base los verifica.
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    descuento_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    base_imponible: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    itbms_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    itbms: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    notas: Mapped[str | None] = mapped_column(Text)

    usuario: Mapped[Usuario] = relationship()
    articulos: Mapped[list["DetalleVenta"]] = relationship(
        back_populates="venta", order_by="DetalleVenta.id"
    )

    __table_args__ = (
        CheckConstraint("subtotal >= 0", name="subtotal_no_negativo"),
        CheckConstraint("descuento_total >= 0", name="descuento_total_no_negativo"),
        CheckConstraint(
            "base_imponible = subtotal - descuento_total", name="base_imponible_exacta"
        ),
        CheckConstraint("itbms_pct >= 0", name="itbms_pct_no_negativo"),
        CheckConstraint("itbms >= 0", name="itbms_no_negativo"),
        CheckConstraint("total = base_imponible + itbms", name="total_exacto"),
    )


class DetalleVenta(Base):
    __tablename__ = "detalle_venta"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    venta_id: Mapped[int] = mapped_column(ForeignKey("ventas.id", ondelete="RESTRICT"))
    variante_id: Mapped[int] = mapped_column(
        ForeignKey("variantes.id", ondelete="RESTRICT"), index=True
    )
    cantidad: Mapped[int]
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # congelado (RN-13)
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # congelado (RN-13)
    # La promoción se guarda por id y por nombre: editarla o renombrarla no altera la venta (RN-13).
    promocion_id: Mapped[int | None] = mapped_column(
        ForeignKey("promociones.id", ondelete="RESTRICT")
    )
    promocion_nombre: Mapped[str | None] = mapped_column(String(100))
    descuento_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("0"))
    descuento_monto: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    descuento_limitado: Mapped[bool] = mapped_column(server_default=text("false"))
    importe_bruto: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    importe_neto: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    venta: Mapped[Venta] = relationship(back_populates="articulos")
    variante: Mapped[Variante] = relationship()

    __table_args__ = (
        UniqueConstraint("venta_id", "variante_id"),
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("precio_unitario >= 0", name="precio_unitario_no_negativo"),
        CheckConstraint("costo_unitario >= 0", name="costo_unitario_no_negativo"),
        CheckConstraint("descuento_pct BETWEEN 0 AND 100", name="descuento_pct_en_rango"),
        CheckConstraint("descuento_monto >= 0", name="descuento_monto_no_negativo"),
        CheckConstraint("importe_bruto = precio_unitario * cantidad", name="importe_bruto_exacto"),
        CheckConstraint(
            "importe_neto = importe_bruto - descuento_monto", name="importe_neto_exacto"
        ),
        # Piso de costo (RN-19): ningún descuento deja el importe por debajo del costo.
        CheckConstraint("importe_neto >= costo_unitario * cantidad", name="piso_de_costo"),
        # Sin descuento manual (RN-14): todo descuento viene de una promoción.
        CheckConstraint(
            "descuento_monto = 0 OR promocion_id IS NOT NULL", name="descuento_solo_con_promocion"
        ),
        # El nombre congelado existe si y solo si hay promoción.
        CheckConstraint(
            "(promocion_id IS NULL) = (promocion_nombre IS NULL)", name="promocion_nombre_congelado"
        ),
    )

    # El producto, la talla y el color se leen de la variante (no se copian: la spec no lo pide).
    @property
    def sku(self) -> str:
        return self.variante.sku

    @property
    def producto(self) -> str:
        return self.variante.producto.nombre

    @property
    def talla(self) -> str:
        return self.variante.talla

    @property
    def color(self) -> str:
        return self.variante.color

    # `cantidad_devuelta` (unidades ya devueltas, RN-15) la declara `models/devoluciones.py` como
    # una columna calculada: así viaja en la misma consulta que la línea.

    @property
    def promocion(self) -> "PromocionCongelada | None":
        """La promoción tal como estaba al vender (id, nombre y porcentaje congelados)."""
        if self.promocion_id is None:
            return None
        return PromocionCongelada(self.promocion_id, self.promocion_nombre, self.descuento_pct)
