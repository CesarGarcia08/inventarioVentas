"""crear movimientos_inventario

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIPOS = (
    "'inventario_inicial', 'entrada_compra', 'venta', 'devolucion', "
    "'ajuste_dano', 'ajuste_extravio', 'ajuste_conteo'"
)
SIN_ORIGEN = "'inventario_inicial', 'ajuste_dano', 'ajuste_extravio', 'ajuste_conteo'"


def upgrade() -> None:
    # Las variantes que ya existen tienen stock 0 y ningún movimiento: ya cumplen stock = suma.
    # venta_id, compra_id y devolucion_id no tienen clave foránea todavía: cada FK se agrega en la
    # migración que crea su tabla (issues #7, #6 y #9).
    op.create_table(
        "movimientos_inventario",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("variante_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column(
            "fecha", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("tipo", sa.String(length=20), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("stock_resultante", sa.Integer(), nullable=False),
        sa.Column("motivo", sa.Text(), nullable=False),
        sa.Column("venta_id", sa.Integer(), nullable=True),
        sa.Column("compra_id", sa.Integer(), nullable=True),
        sa.Column("devolucion_id", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            f"tipo IN ({TIPOS})", name=op.f("ck_movimientos_inventario_tipo_valido")
        ),
        sa.CheckConstraint(
            "(tipo IN ('inventario_inicial', 'entrada_compra', 'devolucion') AND cantidad > 0)"
            " OR (tipo IN ('venta', 'ajuste_dano', 'ajuste_extravio') AND cantidad < 0)"
            " OR (tipo = 'ajuste_conteo' AND cantidad <> 0)",
            name=op.f("ck_movimientos_inventario_signo_segun_tipo"),
        ),
        sa.CheckConstraint(
            "stock_resultante >= 0",
            name=op.f("ck_movimientos_inventario_stock_resultante_no_negativo"),
        ),
        sa.CheckConstraint(
            r"length(btrim(motivo, E' \t\n\r\f\x0B')) > 0",
            name=op.f("ck_movimientos_inventario_motivo_no_vacio"),
        ),
        sa.CheckConstraint(
            "(tipo = 'venta' AND venta_id IS NOT NULL"
            " AND compra_id IS NULL AND devolucion_id IS NULL)"
            " OR (tipo = 'entrada_compra' AND compra_id IS NOT NULL"
            " AND venta_id IS NULL AND devolucion_id IS NULL)"
            " OR (tipo = 'devolucion' AND devolucion_id IS NOT NULL"
            " AND venta_id IS NULL AND compra_id IS NULL)"
            f" OR (tipo IN ({SIN_ORIGEN})"
            " AND venta_id IS NULL AND compra_id IS NULL AND devolucion_id IS NULL)",
            name=op.f("ck_movimientos_inventario_origen_segun_tipo"),
        ),
        sa.ForeignKeyConstraint(
            ["variante_id"],
            ["variantes.id"],
            name=op.f("fk_movimientos_inventario_variante_id_variantes"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            name=op.f("fk_movimientos_inventario_usuario_id_usuarios"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_movimientos_inventario")),
    )
    op.create_index(
        op.f("ix_movimientos_inventario_variante_id_fecha"),
        "movimientos_inventario",
        ["variante_id", "fecha"],
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_movimientos_inventario_variante_id_fecha"), table_name="movimientos_inventario"
    )
    op.drop_table("movimientos_inventario")
