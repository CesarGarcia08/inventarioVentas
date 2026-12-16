"""Alta de usuarios. Lo usan app/crear_usuario.py y la demostración; la API usa vendedores.py."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Rol, Usuario
from app.seguridad import hashear_password

LARGO_MINIMO_PASSWORD = 8
LARGO_MAXIMO_PASSWORD = 256  # el mismo máximo que acepta el inicio de sesión


def crear_usuario(sesion: Session, nombre: str, email: str, rol: str, password: str) -> Usuario:
    """Crea un usuario activo. Lanza ValueError con un mensaje en español si algo no es válido."""
    nombre = nombre.strip()
    email = email.strip().lower()
    if not 1 <= len(nombre) <= 100:
        raise ValueError("El nombre debe tener entre 1 y 100 caracteres.")
    if "@" not in email or len(email) > 255:
        raise ValueError("El correo no es válido.")
    if rol not in {r.value for r in Rol}:
        raise ValueError("El rol debe ser 'administrador' o 'vendedor'.")
    if not LARGO_MINIMO_PASSWORD <= len(password) <= LARGO_MAXIMO_PASSWORD:
        raise ValueError(
            f"La contraseña debe tener entre {LARGO_MINIMO_PASSWORD} y "
            f"{LARGO_MAXIMO_PASSWORD} caracteres."
        )
    if sesion.scalar(select(Usuario.id).where(func.lower(Usuario.email) == email)):
        raise ValueError("Ya existe un usuario con ese correo.")

    usuario = Usuario(nombre=nombre, email=email, rol=rol, password_hash=hashear_password(password))
    sesion.add(usuario)
    try:
        sesion.commit()
    except IntegrityError as error:  # otro proceso lo creó justo ahora
        sesion.rollback()
        raise ValueError("Ya existe un usuario con ese correo.") from error
    return usuario
