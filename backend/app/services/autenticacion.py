"""Inicio de sesión (RN-01, RN-03)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errores import ErrorApi
from app.models import Usuario
from app.schemas.auth import LoginSalida, UsuarioSalida
from app.seguridad import crear_token, hash_falso, verificar_password


def iniciar_sesion(sesion: Session, email: str, password: str) -> LoginSalida:
    usuario = sesion.scalar(select(Usuario).where(func.lower(Usuario.email) == email.lower()))

    # Si el correo no existe se verifica contra un hash de relleno: así tarda lo mismo
    # y no se puede adivinar qué correos están registrados.
    hash_guardado = usuario.password_hash if usuario else hash_falso()
    password_correcta = verificar_password(password, hash_guardado)

    if usuario is None or not password_correcta:
        raise ErrorApi(401, "CREDENCIALES_INVALIDAS", "Correo o contraseña incorrectos.")
    # El estado solo se revela a quien demostró conocer la contraseña.
    if not usuario.activo:
        raise ErrorApi(403, "USUARIO_INACTIVO", "El usuario está desactivado.")

    return LoginSalida(
        access_token=crear_token(usuario.id),
        expira_en=get_settings().jwt_expira_minutos * 60,
        usuario=UsuarioSalida.model_validate(usuario),
    )
