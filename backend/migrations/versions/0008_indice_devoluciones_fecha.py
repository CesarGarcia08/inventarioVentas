"""indice en devoluciones.fecha

Los reportes (issue #10) filtran las devoluciones por rango de fechas, igual que `ventas.fecha`
(que ya tiene su índice desde la migración 0005). Sin este índice cada reporte recorre toda la
tabla `devoluciones`, que crece con el historial.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-15
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(op.f("ix_devoluciones_fecha"), "devoluciones", ["fecha"])


def downgrade() -> None:
    op.drop_index(op.f("ix_devoluciones_fecha"), table_name="devoluciones")
