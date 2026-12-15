"""crear promociones y ligarlas al detalle de venta

Crea `promociones`, agrega `detalle_venta.promocion_nombre` (el nombre congelado al vender, RN-13) y
las restricciones que la migración 0005 dejó pendientes: la clave foránea
`detalle_venta.promocion_id -> promociones.id` y el CHECK de que el nombre es nulo si y solo si
`promocion_id` es nulo. Antes de #8 ninguna venta pudo guardar una promoción, así que no hay
filas que corregir.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "promociones",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("descuento_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("fecha_inicio", sa.Date(), nullable=False),
        sa.Column("fecha_fin", sa.Date(), nullable=False),
        sa.Column("categoria_id", sa.Integer(), nullable=True),
        sa.Column("activa", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("creado_por", sa.Integer(), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "descuento_pct > 0 AND descuento_pct <= 100",
            name=op.f("ck_promociones_descuento_pct_en_rango"),
        ),
        sa.CheckConstraint(
            "fecha_fin >= fecha_inicio", name=op.f("ck_promociones_fechas_en_orden")
        ),
        sa.ForeignKeyConstraint(
            ["categoria_id"],
            ["categorias.id"],
            name=op.f("fk_promociones_categoria_id_categorias"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["creado_por"],
            ["usuarios.id"],
            name=op.f("fk_promociones_creado_por_usuarios"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_promociones")),
    )
    op.create_index(
        "ix_promociones_fecha_inicio_fecha_fin", "promociones", ["fecha_inicio", "fecha_fin"]
    )

    op.add_column("detalle_venta", sa.Column("promocion_nombre", sa.String(100), nullable=True))
    op.create_check_constraint(
        op.f("ck_detalle_venta_promocion_nombre_congelado"),
        "detalle_venta",
        "(promocion_id IS NULL) = (promocion_nombre IS NULL)",
    )
    op.create_foreign_key(
        op.f("fk_detalle_venta_promocion_id_promociones"),
        "detalle_venta",
        "promociones",
        ["promocion_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    # Destructivo con datos: se pierden las promociones y el nombre congelado de las ventas
    # (`promocion_id` queda como número suelto, sin clave foránea, como en 0005). Bajar de versión
    # es solo para desarrollo, no para la base real.
    op.drop_constraint(
        op.f("fk_detalle_venta_promocion_id_promociones"), "detalle_venta", type_="foreignkey"
    )
    op.drop_constraint(
        op.f("ck_detalle_venta_promocion_nombre_congelado"), "detalle_venta", type_="check"
    )
    op.drop_column("detalle_venta", "promocion_nombre")
    op.drop_index("ix_promociones_fecha_inicio_fecha_fin", table_name="promociones")
    op.drop_table("promociones")
