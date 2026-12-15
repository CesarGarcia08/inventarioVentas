"""crear alertas_stock

Alertas de stock bajo (issue #11, RN-23). Una alerta abierta (`repuesta_en` NULL) por variante como
máximo: el índice único parcial es la garantía final de que no se repite hasta reponer. Esta tabla
no se concede al rol `mcp_lector`: el servidor MCP no la usa.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "alertas_stock",
        sa.Column("id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("variante_id", sa.Integer(), nullable=False),
        sa.Column("stock_al_emitir", sa.Integer(), nullable=False),
        sa.Column("stock_minimo", sa.Integer(), nullable=False),
        sa.Column(
            "emitida_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("estado_envio", sa.String(length=10), server_default="pendiente", nullable=False),
        sa.Column("error_envio", sa.Text(), nullable=True),
        sa.Column("enviada_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("repuesta_en", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "stock_al_emitir >= 0", name=op.f("ck_alertas_stock_stock_al_emitir_no_negativo")
        ),
        sa.CheckConstraint(
            "stock_minimo >= 0", name=op.f("ck_alertas_stock_stock_minimo_no_negativo")
        ),
        sa.CheckConstraint(
            "estado_envio IN ('pendiente', 'enviada', 'fallida')",
            name=op.f("ck_alertas_stock_estado_envio_valido"),
        ),
        sa.ForeignKeyConstraint(
            ["variante_id"],
            ["variantes.id"],
            name=op.f("fk_alertas_stock_variante_id_variantes"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alertas_stock")),
    )
    op.create_index(op.f("ix_alertas_stock_variante_id"), "alertas_stock", ["variante_id"])
    op.create_index(
        "uq_alertas_stock_variante_abierta",
        "alertas_stock",
        ["variante_id"],
        unique=True,
        postgresql_where=sa.text("repuesta_en IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_alertas_stock_variante_abierta", table_name="alertas_stock")
    op.drop_index(op.f("ix_alertas_stock_variante_id"), table_name="alertas_stock")
    op.drop_table("alertas_stock")
