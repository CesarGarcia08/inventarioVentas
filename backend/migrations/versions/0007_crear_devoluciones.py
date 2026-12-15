"""crear devoluciones y detalle_devolucion

Agrega también la clave foránea `movimientos_inventario.devolucion_id -> devoluciones.id` que la
migración 0003 dejó pendiente. En la primera subida ningún movimiento tiene `devolucion_id` (no
había rutas de devoluciones), así que la clave se agrega sin datos que corregir.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Igual que el CHECK `motivo_no_vacio` de `movimientos_inventario` (migración 0003).
MOTIVO_NO_VACIO = r"length(btrim(motivo, E' \t\n\r\f\x0B')) > 0"


def upgrade() -> None:
    op.create_table(
        "devoluciones",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("venta_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column(
            "fecha", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("motivo", sa.Text(), nullable=False),
        sa.Column("monto_base", sa.Numeric(12, 2), nullable=False),
        sa.Column("monto_itbms", sa.Numeric(12, 2), nullable=False),
        sa.Column("monto_reembolso", sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint(MOTIVO_NO_VACIO, name=op.f("ck_devoluciones_motivo_no_vacio")),
        sa.CheckConstraint("monto_base >= 0", name=op.f("ck_devoluciones_monto_base_no_negativo")),
        sa.CheckConstraint(
            "monto_itbms >= 0", name=op.f("ck_devoluciones_monto_itbms_no_negativo")
        ),
        sa.CheckConstraint(
            "monto_reembolso = monto_base + monto_itbms",
            name=op.f("ck_devoluciones_reembolso_exacto"),
        ),
        sa.ForeignKeyConstraint(
            ["venta_id"],
            ["ventas.id"],
            name=op.f("fk_devoluciones_venta_id_ventas"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            name=op.f("fk_devoluciones_usuario_id_usuarios"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_devoluciones")),
    )
    op.create_index(op.f("ix_devoluciones_venta_id"), "devoluciones", ["venta_id"])

    op.create_table(
        "detalle_devolucion",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("devolucion_id", sa.Integer(), nullable=False),
        sa.Column("detalle_venta_id", sa.Integer(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("monto_base", sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint("cantidad > 0", name=op.f("ck_detalle_devolucion_cantidad_positiva")),
        sa.CheckConstraint(
            "monto_base >= 0", name=op.f("ck_detalle_devolucion_monto_base_no_negativo")
        ),
        sa.ForeignKeyConstraint(
            ["devolucion_id"],
            ["devoluciones.id"],
            name=op.f("fk_detalle_devolucion_devolucion_id_devoluciones"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["detalle_venta_id"],
            ["detalle_venta.id"],
            name=op.f("fk_detalle_devolucion_detalle_venta_id_detalle_venta"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_detalle_devolucion")),
        sa.UniqueConstraint(
            "devolucion_id", "detalle_venta_id", name=op.f("uq_detalle_devolucion_devolucion_id")
        ),
    )
    op.create_index(
        op.f("ix_detalle_devolucion_detalle_venta_id"), "detalle_devolucion", ["detalle_venta_id"]
    )

    op.create_foreign_key(
        op.f("fk_movimientos_inventario_devolucion_id_devoluciones"),
        "movimientos_inventario",
        "devoluciones",
        ["devolucion_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    # Destructivo con datos: se pierden las devoluciones y su detalle. Los movimientos
    # `devolucion` conservan su `devolucion_id` (sin clave foránea, como en 0003) para no romper
    # stock = suma de movimientos, y por eso volver a subir a 0007 falla si quedaron movimientos
    # de devoluciones borradas. Bajar de versión es solo para desarrollo, no para la base real.
    op.drop_constraint(
        op.f("fk_movimientos_inventario_devolucion_id_devoluciones"),
        "movimientos_inventario",
        type_="foreignkey",
    )
    op.drop_index(op.f("ix_detalle_devolucion_detalle_venta_id"), table_name="detalle_devolucion")
    op.drop_table("detalle_devolucion")
    op.drop_index(op.f("ix_devoluciones_venta_id"), table_name="devoluciones")
    op.drop_table("devoluciones")
