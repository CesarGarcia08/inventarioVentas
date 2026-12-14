"""crear categorias, productos y variantes

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "categorias",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categorias")),
    )
    op.create_index(
        op.f("uq_categorias_nombre_minuscula"),
        "categorias",
        [sa.text("lower(nombre)")],
        unique=True,
    )

    op.create_table(
        "productos",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("nombre", sa.String(length=150), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("categoria_id", sa.Integer(), nullable=False),
        sa.Column("precio_costo", sa.Numeric(12, 2), nullable=False),
        sa.Column("precio_venta", sa.Numeric(12, 2), nullable=False),
        sa.Column("activo", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("precio_costo >= 0", name=op.f("ck_productos_precio_costo_no_negativo")),
        sa.CheckConstraint("precio_venta > 0", name=op.f("ck_productos_precio_venta_positivo")),
        sa.CheckConstraint(
            "precio_venta >= precio_costo",
            name=op.f("ck_productos_precio_venta_mayor_o_igual_costo"),
        ),
        sa.ForeignKeyConstraint(
            ["categoria_id"],
            ["categorias.id"],
            name=op.f("fk_productos_categoria_id_categorias"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_productos")),
    )
    op.create_index(op.f("ix_productos_categoria_id"), "productos", ["categoria_id"])

    op.create_table(
        "variantes",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("producto_id", sa.Integer(), nullable=False),
        sa.Column("sku", sa.String(length=40), nullable=False),
        sa.Column("talla", sa.String(length=20), nullable=False),
        sa.Column("color", sa.String(length=30), nullable=False),
        sa.Column("stock", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("stock_minimo", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("stock >= 0", name=op.f("ck_variantes_stock_no_negativo")),
        sa.CheckConstraint("stock_minimo >= 0", name=op.f("ck_variantes_stock_minimo_no_negativo")),
        sa.ForeignKeyConstraint(
            ["producto_id"],
            ["productos.id"],
            name=op.f("fk_variantes_producto_id_productos"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_variantes")),
        sa.UniqueConstraint("sku", name=op.f("uq_variantes_sku")),
    )
    op.create_index(
        op.f("uq_variantes_producto_talla_color_minuscula"),
        "variantes",
        ["producto_id", sa.text("lower(talla)"), sa.text("lower(color)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(op.f("uq_variantes_producto_talla_color_minuscula"), table_name="variantes")
    op.drop_table("variantes")
    op.drop_index(op.f("ix_productos_categoria_id"), table_name="productos")
    op.drop_table("productos")
    op.drop_index(op.f("uq_categorias_nombre_minuscula"), table_name="categorias")
    op.drop_table("categorias")
