"""Esquemas de M1 (api.md, sección 4)."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from app.schemas.comun import sin_caracter_nulo


class LoginEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")  # campos desconocidos: 422

    # El correo se limpia de espacios laterales; la contraseña NO (los espacios cuentan).
    email: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
        AfterValidator(sin_caracter_nulo),
    ]
    password: Annotated[str, StringConstraints(min_length=1, max_length=256)]


class UsuarioSalida(BaseModel):
    """Nunca incluye password_hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    email: str
    rol: str


class LoginSalida(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expira_en: int
    usuario: UsuarioSalida
