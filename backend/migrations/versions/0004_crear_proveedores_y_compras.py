"""crear proveedores, compras y detalle_compra

Agrega también la clave foránea `movimientos_inventario.compra_id -> compras.id` que la migración
0003 dejó pendiente.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "proveedores",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("contacto", sa.String(length=100), nullable=True),
        sa.Column("telefono", sa.String(length=30), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("activo", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proveedores")),
    )

    op.create_table(
        "compras",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("proveedor_id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column(
            "fecha", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("numero_documento", sa.String(length=50), nullable=True),
        sa.Column("notas", sa.Text(), nullable=True),
        sa.Column("total", sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint("total >= 0", name=op.f("ck_compras_total_no_negativo")),
        sa.ForeignKeyConstraint(
            ["proveedor_id"],
            ["proveedores.id"],
            name=op.f("fk_compras_proveedor_id_proveedores"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            ["usuarios.id"],
            name=op.f("fk_compras_usuario_id_usuarios"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_compras")),
    )
    op.create_index(op.f("ix_compras_proveedor_id"), "compras", ["proveedor_id"])
    op.create_index(op.f("ix_compras_fecha"), "compras", ["fecha"])

    op.create_table(
        "detalle_compra",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("compra_id", sa.Integer(), nullable=False),
        sa.Column("variante_id", sa.Integer(), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("costo_unitario", sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint("cantidad > 0", name=op.f("ck_detalle_compra_cantidad_positiva")),
        sa.CheckConstraint(
            "costo_unitario >= 0", name=op.f("ck_detalle_compra_costo_unitario_no_negativo")
        ),
        sa.ForeignKeyConstraint(
            ["compra_id"],
            ["compras.id"],
            name=op.f("fk_detalle_compra_compra_id_compras"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["variante_id"],
            ["variantes.id"],
            name=op.f("fk_detalle_compra_variante_id_variantes"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_detalle_compra")),
        sa.UniqueConstraint("compra_id", "variante_id", name=op.f("uq_detalle_compra_compra_id")),
    )
    op.create_index(op.f("ix_detalle_compra_variante_id"), "detalle_compra", ["variante_id"])

    # En la primera subida ningún movimiento tiene `compra_id` (no había rutas de compras), así
    # que la clave foránea se agrega sin datos que corregir. Si antes se bajó a 0003 con compras
    # registradas, sus movimientos apuntan a compras borradas y esta subida falla: ver downgrade().
    op.create_foreign_key(
        op.f("fk_movimientos_inventario_compra_id_compras"),
        "movimientos_inventario",
        "compras",
        ["compra_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    # Destructivo con datos: se pierden los documentos de compra. Los movimientos `entrada_compra`
    # conservan su `compra_id` (sin clave foránea, como en 0003) para no romper stock = suma de
    # movimientos, y por eso volver a subir a 0004 falla si quedaron movimientos de compras
    # borradas. Bajar de versión es solo para desarrollo, no para la base real.
    op.drop_constraint(
        op.f("fk_movimientos_inventario_compra_id_compras"),
        "movimientos_inventario",
        type_="foreignkey",
    )
    op.drop_index(op.f("ix_detalle_compra_variante_id"), table_name="detalle_compra")
    op.drop_table("detalle_compra")
    op.drop_index(op.f("ix_compras_fecha"), table_name="compras")
    op.drop_index(op.f("ix_compras_proveedor_id"), table_name="compras")
    op.drop_table("compras")
    op.drop_table("proveedores")
