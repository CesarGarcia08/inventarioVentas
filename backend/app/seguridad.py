"""Contraseñas con Argon2 y sesión con JWT (RN-01)."""

from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.config import get_settings

# Solo se acepta este algoritmo al leer un token (evita `alg: none` y confusiones de algoritmo).
ALGORITMO_JWT = "HS256"

_hasher = PasswordHash((Argon2Hasher(),))


def hashear_password(password: str) -> str:
    return _hasher.hash(password)


def verificar_password(password: str, password_hash: str) -> bool:
    return _hasher.verify(password, password_hash)


@lru_cache
def hash_falso() -> str:
    """Hash de relleno: se verifica cuando el correo no existe, para tardar lo mismo."""
    return _hasher.hash("contrasena-de-relleno")


class TokenVencido(Exception):
    pass


class TokenInvalido(Exception):
    pass


def crear_token(usuario_id: int) -> str:
    ahora = datetime.now(UTC)
    datos = {
        "sub": str(usuario_id),
        "iat": ahora,
        "exp": ahora + timedelta(minutes=get_settings().jwt_expira_minutos),
    }
    return jwt.encode(datos, get_settings().jwt_secret, algorithm=ALGORITMO_JWT)


def leer_token(token: str) -> int:
    """Devuelve el id del usuario del token, o lanza TokenVencido / TokenInvalido."""
    try:
        datos = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[ALGORITMO_JWT],
            options={"require": ["exp", "sub"]},
        )
        return int(datos["sub"])
    except jwt.ExpiredSignatureError as error:
        raise TokenVencido from error
    except (jwt.InvalidTokenError, ValueError) as error:
        raise TokenInvalido from error
