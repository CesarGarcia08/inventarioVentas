"""Esquemas de la gestión de vendedores y del perfil propio (api.md, sección 4)."""

import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.comun import (
    Cambios,
    Entrada,
    FechaHoraSalida,
    sin_caracter_nulo,
    texto_obligatorio,
)
from app.services.usuarios import LARGO_MAXIMO_PASSWORD, LARGO_MINIMO_PASSWORD

_CORREO = re.compile(r"[^\s@]+@[^\s@]+")


def _correo_valido(valor: str) -> str:
    if not _CORREO.fullmatch(valor):
        raise ValueError("Escribe un correo válido, por ejemplo ana@tienda.com.")
    valor = valor.lower()
    if len(valor) > 255:  # algunas letras ocupan más en minúscula
        raise ValueError("El correo no puede pasar de 255 caracteres.")
    return valor


Nombre = texto_obligatorio(100)
Correo = Annotated[texto_obligatorio(255), AfterValidator(_correo_valido)]
# La contraseña no se recorta: los espacios cuentan, igual que al iniciar sesión.
PasswordNueva = Annotated[
    str,
    StringConstraints(min_length=LARGO_MINIMO_PASSWORD, max_length=LARGO_MAXIMO_PASSWORD),
    AfterValidator(sin_caracter_nulo),
]


class VendedorCrear(Entrada):
    nombre: Nombre
    email: Correo
    password: PasswordNueva


class VendedorCambios(Cambios):
    nombre: Nombre = None
    email: Correo = None
    password: PasswordNueva = None
    activo: Annotated[bool, Field(strict=True)] = None


class PerfilCambios(Cambios):
    """`password_actual` solo hace falta para cambiar el correo o la contraseña."""

    nombre: Nombre = None
    email: Correo = None
    password_nueva: PasswordNueva = None
    password_actual: Annotated[str, StringConstraints(min_length=1, max_length=256)] = None


class VendedorSalida(BaseModel):
    """Nunca incluye la contraseña ni su hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    email: str
    activo: bool
    creado_en: FechaHoraSalida
