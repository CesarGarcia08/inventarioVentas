"""Tabla `usuarios` (data-model.md, M1)."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Identity, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Rol(StrEnum):
    ADMINISTRADOR = "administrador"
    VENDEDOR = "vendedor"


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255))
    password_hash: Mapped[str] = mapped_column(String(255))
    rol: Mapped[str] = mapped_column(String(20))
    activo: Mapped[bool] = mapped_column(server_default=text("true"))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "rol IN (" + ", ".join(f"'{rol.value}'" for rol in Rol) + ")", name="rol_valido"
        ),
    )


# El correo es único sin distinguir mayúsculas (RN-03).
Index("uq_usuarios_email_minuscula", func.lower(Usuario.email), unique=True)
