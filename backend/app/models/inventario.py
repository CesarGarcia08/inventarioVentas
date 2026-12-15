"""Tabla `movimientos_inventario` (data-model.md, M6)."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Identity, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.catalogo import Variante
from app.models.usuario import Usuario

MOTIVO_NO_VACIO = r"length(btrim(motivo, E' \t\n\r\f\x0B')) > 0"


class TipoMovimiento(StrEnum):
    INVENTARIO_INICIAL = "inventario_inicial"
    ENTRADA_COMPRA = "entrada_compra"
    VENTA = "venta"
    DEVOLUCION = "devolucion"
    AJUSTE_DANO = "ajuste_dano"
    AJUSTE_EXTRAVIO = "ajuste_extravio"
    AJUSTE_CONTEO = "ajuste_conteo"


def _lista(*tipos: TipoMovimiento) -> str:
    return "(" + ", ".join(f"'{tipo.value}'" for tipo in tipos) + ")"


_SUMAN = _lista(
    TipoMovimiento.INVENTARIO_INICIAL, TipoMovimiento.ENTRADA_COMPRA, TipoMovimiento.DEVOLUCION
)
_RESTAN = _lista(TipoMovimiento.VENTA, TipoMovimiento.AJUSTE_DANO, TipoMovimiento.AJUSTE_EXTRAVIO)
_SIN_ORIGEN = _lista(
    TipoMovimiento.INVENTARIO_INICIAL,
    TipoMovimiento.AJUSTE_DANO,
    TipoMovimiento.AJUSTE_EXTRAVIO,
    TipoMovimiento.AJUSTE_CONTEO,
)

# RN-20: cada tipo tiene exactamente un origen (o ninguno).
_ORIGEN_VALIDO = f"""
    (tipo = 'venta' AND venta_id IS NOT NULL AND compra_id IS NULL AND devolucion_id IS NULL)
    OR (tipo = 'entrada_compra' AND compra_id IS NOT NULL
        AND venta_id IS NULL AND devolucion_id IS NULL)
    OR (tipo = 'devolucion' AND devolucion_id IS NOT NULL
        AND venta_id IS NULL AND compra_id IS NULL)
    OR (tipo IN {_SIN_ORIGEN}
        AND venta_id IS NULL AND compra_id IS NULL AND devolucion_id IS NULL)
"""


class MovimientoInventario(Base):
    __tablename__ = "movimientos_inventario"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    variante_id: Mapped[int] = mapped_column(ForeignKey("variantes.id", ondelete="RESTRICT"))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"))
    # `now()` es el inicio de la transacción: dos movimientos pueden empatar; el orden real es `id`.
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    tipo: Mapped[str] = mapped_column(String(20))
    cantidad: Mapped[int]  # con signo
    stock_resultante: Mapped[int]
    motivo: Mapped[str] = mapped_column(Text)
    # Las claves foráneas de origen llegan con cada tabla: `compra_id` en la migración 0004 (#6),
    # `venta_id` en la 0005 (#7) y `devolucion_id` en la 0007 (#9).
    venta_id: Mapped[int | None] = mapped_column(ForeignKey("ventas.id", ondelete="RESTRICT"))
    compra_id: Mapped[int | None] = mapped_column(ForeignKey("compras.id", ondelete="RESTRICT"))
    devolucion_id: Mapped[int | None] = mapped_column(
        ForeignKey("devoluciones.id", ondelete="RESTRICT")
    )

    variante: Mapped[Variante] = relationship()
    usuario: Mapped[Usuario] = relationship()

    __table_args__ = (
        CheckConstraint("tipo IN " + _lista(*TipoMovimiento), name="tipo_valido"),
        CheckConstraint(
            f"(tipo IN {_SUMAN} AND cantidad > 0) OR (tipo IN {_RESTAN} AND cantidad < 0)"
            f" OR (tipo = 'ajuste_conteo' AND cantidad <> 0)",
            name="signo_segun_tipo",
        ),
        CheckConstraint("stock_resultante >= 0", name="stock_resultante_no_negativo"),
        # No vale un motivo hecho solo de espacios, tabuladores o saltos de línea. La lista es fija
        # para que no dependa del idioma de la base; el servicio ya rechaza los demás espacios.
        CheckConstraint(MOTIVO_NO_VACIO, name="motivo_no_vacio"),
        CheckConstraint(_ORIGEN_VALIDO, name="origen_segun_tipo"),
        Index("ix_movimientos_inventario_variante_id_fecha", "variante_id", "fecha"),
    )

    @property
    def sku(self) -> str:
        return self.variante.sku
