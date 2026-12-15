"""Dependencias de seguridad: usuario actual y control de rol (RN-02, RN-03)."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.database import SesionDep, get_engine
from app.errores import ErrorApi
from app.models import Rol, Usuario
from app.seguridad import TokenInvalido, TokenVencido, leer_token

_esquema = HTTPBearer(auto_error=False, description="Token de POST /api/auth/login")
_ENCABEZADO_401 = {"WWW-Authenticate": "Bearer"}


def _cargar_usuario(sesion: Session, credenciales: HTTPAuthorizationCredentials | None) -> Usuario:
    """Lee el token y recarga al usuario de la base en cada solicitud.

    Así, desactivar a un usuario o cambiarle el rol se aplica de inmediato, sin esperar
    a que venza su token.
    """
    if credenciales is None:
        raise ErrorApi(401, "NO_AUTENTICADO", "Falta iniciar sesión.", headers=_ENCABEZADO_401)
    try:
        usuario_id = leer_token(credenciales.credentials)
    except TokenVencido:
        raise ErrorApi(401, "TOKEN_VENCIDO", "La sesión venció.", headers=_ENCABEZADO_401) from None
    except TokenInvalido:
        raise ErrorApi(
            401, "TOKEN_INVALIDO", "El token no es válido.", headers=_ENCABEZADO_401
        ) from None

    usuario = sesion.get(Usuario, usuario_id)
    if usuario is None:
        raise ErrorApi(401, "TOKEN_INVALIDO", "El token no es válido.", headers=_ENCABEZADO_401)
    if not usuario.activo:
        raise ErrorApi(403, "USUARIO_INACTIVO", "El usuario está desactivado.")
    return usuario


def usuario_actual(
    sesion: SesionDep,
    credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_esquema)],
) -> Usuario:
    return _cargar_usuario(sesion, credenciales)


UsuarioActual = Annotated[Usuario, Depends(usuario_actual)]


def requiere_rol(*roles: Rol):
    """Dependencia para rutas restringidas: `Depends(requiere_rol(Rol.ADMINISTRADOR))`."""
    permitidos = {rol.value for rol in roles}

    def comprobar(usuario: UsuarioActual) -> Usuario:
        if usuario.rol not in permitidos:
            raise ErrorApi(403, "PERMISO_DENEGADO", "Tu rol no puede usar esta ruta.")
        return usuario

    return comprobar


def requiere_rol_sin_sesion(*roles: Rol):
    """Como `requiere_rol`, pero con una sesión propia que se cierra al terminar la comprobación.

    Para rutas que después esperan mucho (el asistente de IA espera al modelo): no retienen una
    conexión de la base mientras tanto. El usuario devuelto queda desconectado de la sesión.
    """
    permitidos = {rol.value for rol in roles}

    def comprobar(
        engine: Annotated[Engine, Depends(get_engine)],
        credenciales: Annotated[HTTPAuthorizationCredentials | None, Depends(_esquema)],
    ) -> Usuario:
        with Session(engine, expire_on_commit=False) as sesion:
            usuario = _cargar_usuario(sesion, credenciales)
            if usuario.rol not in permitidos:
                raise ErrorApi(403, "PERMISO_DENEGADO", "Tu rol no puede usar esta ruta.")
            return usuario

    return comprobar
