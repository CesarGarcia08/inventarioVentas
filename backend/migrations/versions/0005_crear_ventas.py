"""crear ventas y detalle_venta

Agrega también la clave foránea `movimientos_inventario.venta_id -> ventas.id` que la migración
0003 dejó pendiente. `detalle_venta.promocion_id` queda como INTEGER sin clave foránea: la tabla
`promociones` la crea el issue #8, que agrega esa clave (igual que `compra_id` con el issue #6).

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ventas",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column(
            "fecha", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("subtotal", sa.Numeric(12, 2), nullable=False),
        sa.Column("descuento_total", sa.Numeric(12, 2), nullable=False),
        sa.Column("base_imponible", sa.Numeric(12, 2), nullable=False),
        sa.Column("itbms_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("itbms", sa.Numeric(12, 2), nullable=False),
        sa.Column("total", sa.Numeric(12, 2), nullable=False),
        sa.Column("notas", sa.Text(), nullable=True),
        sa.CheckConstraint("subtotal >= 0", name=op.f("ck_ventas_subtotal_no_negativo")),
        sa.CheckConstraint(
            "descuento_total >= 0", name=op.f("ck_ventas_descuento_total_no_negativo")
        ),
        sa.CheckConstraint(
            "base_imponible = subtotal - descuento_total",
            name=op.f("ck_ventas_base_imponible_exacta"),
        ),
        sa.CheckConstraint("itbms_pct >= 0", name=op.f("ck_ventas_itbms_pct_no_negativo")),
        sa.CheckConstraint("itbms >= 0", name=op.f("ck_ventas_itbms_no_negativo")),
        sa.CheckConstraint("total = base_imponible + itbms", name=op.f("ck_ventas_total_exacto")),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            name=op.f("fk_ventas_usuario_id_usuarios"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ventas")),
    )
    op.create_index(op.f("ix_ventas_fecha"), "ventas", ["fecha"])

    op.create_table(
        "detalle_venta",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("venta_id", sa.Integer(), nullable=False),
        sa.Column("variante_id", sa.Integer(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("precio_unitario", sa.Numeric(12, 2), nullable=False),
        sa.Column("costo_unitario", sa.Numeric(12, 2), nullable=False),
        sa.Column("promocion_id", sa.Integer(), nullable=True),
        sa.Column("descuento_pct", sa.Numeric(5, 2), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "descuento_monto", sa.Numeric(12, 2), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "descuento_limitado", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("importe_bruto", sa.Numeric(12, 2), nullable=False),
        sa.Column("importe_neto", sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint("cantidad > 0", name=op.f("ck_detalle_venta_cantidad_positiva")),
        sa.CheckConstraint(
            "precio_unitario >= 0", name=op.f("ck_detalle_venta_precio_unitario_no_negativo")
        ),
        sa.CheckConstraint(
            "costo_unitario >= 0", name=op.f("ck_detalle_venta_costo_unitario_no_negativo")
        ),
        sa.CheckConstraint(
            "descuento_pct BETWEEN 0 AND 100", name=op.f("ck_detalle_venta_descuento_pct_en_rango")
        ),
        sa.CheckConstraint(
            "descuento_monto >= 0", name=op.f("ck_detalle_venta_descuento_monto_no_negativo")
        ),
        sa.CheckConstraint(
            "importe_bruto = precio_unitario * cantidad",
            name=op.f("ck_detalle_venta_importe_bruto_exacto"),
        ),
        sa.CheckConstraint(
            "importe_neto = importe_bruto - descuento_monto",
            name=op.f("ck_detalle_venta_importe_neto_exacto"),
        ),
        sa.CheckConstraint(
            "importe_neto >= costo_unitario * cantidad", name=op.f("ck_detalle_venta_piso_de_costo")
        ),
        sa.CheckConstraint(
            "descuento_monto = 0 OR promocion_id IS NOT NULL",
            name=op.f("ck_detalle_venta_descuento_solo_con_promocion"),
        ),
        sa.ForeignKeyConstraint(
            ["venta_id"],
            ["ventas.id"],
            name=op.f("fk_detalle_venta_venta_id_ventas"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["variante_id"],
            ["variantes.id"],
            name=op.f("fk_detalle_venta_variante_id_variantes"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_detalle_venta")),
        sa.UniqueConstraint("venta_id", "variante_id", name=op.f("uq_detalle_venta_venta_id")),
    )
    op.create_index(op.f("ix_detalle_venta_variante_id"), "detalle_venta", ["variante_id"])

    # En la primera subida ningún movimiento tiene `venta_id` (no había rutas de ventas), así que
    # la clave foránea se agrega sin datos que corregir. Si antes se bajó a 0004 con ventas
    # registradas, sus movimientos apuntan a ventas borradas y esta subida falla: ver downgrade().
    op.create_foreign_key(
        op.f("fk_movimientos_inventario_venta_id_ventas"),
        "movimientos_inventario",
        "ventas",
        ["venta_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    # Destructivo con datos: se pierden las ventas y su detalle. Los movimientos `venta` conservan
    # su `venta_id` (sin clave foránea, como en 0003/0004) para no romper stock = suma de
    # movimientos, y por eso volver a subir a 0005 falla si quedaron movimientos de ventas
    # borradas. Bajar de versión es solo para desarrollo, no para la base real.
    op.drop_constraint(
        op.f("fk_movimientos_inventario_venta_id_ventas"),
        "movimientos_inventario",
        type_="foreignkey",
    )
    op.drop_index(op.f("ix_detalle_venta_variante_id"), table_name="detalle_venta")
    op.drop_table("detalle_venta")
    op.drop_index(op.f("ix_ventas_fecha"), table_name="ventas")
    op.drop_table("ventas")
