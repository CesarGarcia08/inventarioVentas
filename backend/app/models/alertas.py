"""Tabla `alertas_stock` (data-model.md, M7)."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.catalogo import Variante

ESTADOS_ENVIO = ("pendiente", "enviada", "fallida")


class AlertaStock(Base):
    __tablename__ = "alertas_stock"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    variante_id: Mapped[int] = mapped_column(ForeignKey("variantes.id", ondelete="RESTRICT"))
    stock_al_emitir: Mapped[int]
    stock_minimo: Mapped[int]  # copia del mínimo al emitir
    emitida_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    estado_envio: Mapped[str] = mapped_column(String(10), server_default="pendiente")
    error_envio: Mapped[str | None] = mapped_column(Text)
    enviada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    repuesta_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # NULL = abierta

    variante: Mapped[Variante] = relationship()

    __table_args__ = (
        CheckConstraint("stock_al_emitir >= 0", name="stock_al_emitir_no_negativo"),
        CheckConstraint("stock_minimo >= 0", name="stock_minimo_no_negativo"),
        CheckConstraint(
            "estado_envio IN ('pendiente', 'enviada', 'fallida')", name="estado_envio_valido"
        ),
        Index("ix_alertas_stock_variante_id", "variante_id"),
        # Como máximo una alerta abierta por variante: no se repite hasta reponer (RN-23).
        Index(
            "uq_alertas_stock_variante_abierta",
            "variante_id",
            unique=True,
            postgresql_where=text("repuesta_en IS NULL"),
        ),
    )
