"""Tabla `promociones` (data-model.md, M5)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.catalogo import Categoria


class Promocion(Base):
    __tablename__ = "promociones"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100))
    descuento_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    fecha_inicio: Mapped[date] = mapped_column(Date)  # inclusiva (RN-17)
    fecha_fin: Mapped[date] = mapped_column(Date)  # inclusiva (RN-17)
    # Sin categoría: promoción de temporada, aplica a todo el catálogo.
    categoria_id: Mapped[int | None] = mapped_column(
        ForeignKey("categorias.id", ondelete="RESTRICT")
    )
    activa: Mapped[bool] = mapped_column(server_default=text("true"))
    creado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    categoria: Mapped[Categoria | None] = relationship()

    __table_args__ = (
        CheckConstraint(
            "descuento_pct > 0 AND descuento_pct <= 100", name="descuento_pct_en_rango"
        ),
        CheckConstraint("fecha_fin >= fecha_inicio", name="fechas_en_orden"),
        Index("ix_promociones_fecha_inicio_fecha_fin", "fecha_inicio", "fecha_fin"),
    )

    def vigente_el(self, hoy: date) -> bool:
        """RN-17: activa y `fecha_inicio <= hoy <= fecha_fin`, extremos inclusivos."""
        return self.activa and self.fecha_inicio <= hoy <= self.fecha_fin
