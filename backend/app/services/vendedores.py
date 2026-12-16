"""Gestión de vendedores y perfil propio del administrador (RN-02, RN-03)."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errores import ErrorApi, no_encontrado
from app.models import Rol, Usuario
from app.schemas.usuarios import PerfilCambios, VendedorCambios, VendedorCrear
from app.seguridad import hashear_password, verificar_password
from app.services.comun import id_posible

_SOLO_VENDEDORES = Usuario.rol == Rol.VENDEDOR.value


def _guardar(sesion: Session) -> None:
    """Confirma. El único índice único que puede chocar es el del correo (RN-03)."""
    try:
        sesion.commit()
    except IntegrityError as error:
        sesion.rollback()
        if getattr(error.orig, "sqlstate", None) != "23505":  # no es un valor repetido
            raise
        raise ErrorApi(
            409, "EMAIL_DUPLICADO", "Ya existe un usuario con ese correo.", {"campo": "email"}
        ) from None


def listar_vendedores(
    sesion: Session, *, activo: bool | None, pagina: int, tamano: int
) -> tuple[list[Usuario], int]:
    condiciones = [_SOLO_VENDEDORES]
    if activo is not None:
        condiciones.append(Usuario.activo.is_(activo))
    total = sesion.scalar(select(func.count()).select_from(Usuario).where(*condiciones))
    vendedores = sesion.scalars(
        select(Usuario)
        .where(*condiciones)
        .order_by(func.lower(Usuario.nombre), Usuario.id)
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(vendedores), total


def obtener_vendedor(sesion: Session, vendedor_id: int, *, bloquear: bool = False) -> Usuario:
    """Un administrador se trata como inexistente: aquí solo se gestionan vendedores."""
    consulta = select(Usuario).where(Usuario.id == vendedor_id, _SOLO_VENDEDORES)
    if bloquear:
        consulta = consulta.with_for_update()
    vendedor = sesion.scalar(consulta) if id_posible(vendedor_id) else None
    if vendedor is None:
        raise no_encontrado("vendedor", vendedor_id)
    return vendedor


def crear_vendedor(sesion: Session, datos: VendedorCrear) -> Usuario:
    vendedor = Usuario(
        nombre=datos.nombre,
        email=datos.email,
        rol=Rol.VENDEDOR.value,
        password_hash=hashear_password(datos.password),
    )
    sesion.add(vendedor)
    _guardar(sesion)
    return vendedor


def actualizar_vendedor(sesion: Session, vendedor_id: int, datos: VendedorCambios) -> Usuario:
    vendedor = obtener_vendedor(sesion, vendedor_id, bloquear=True)
    cambios = datos.model_dump(exclude_unset=True)
    if "password" in cambios:
        vendedor.password_hash = hashear_password(cambios.pop("password"))
    for campo, valor in cambios.items():
        setattr(vendedor, campo, valor)
    _guardar(sesion)
    return vendedor


def eliminar_vendedor(sesion: Session, vendedor_id: int) -> None:
    """Solo sin historial: las claves foráneas (RESTRICT) impiden borrar a quien registró algo."""
    vendedor = obtener_vendedor(sesion, vendedor_id, bloquear=True)
    sesion.delete(vendedor)
    try:
        sesion.commit()
    except IntegrityError:
        sesion.rollback()
        raise ErrorApi(
            409,
            "USUARIO_CON_HISTORIAL",
            "Este vendedor ya registró operaciones y no se puede eliminar. Desactívalo.",
        ) from None


def actualizar_perfil(sesion: Session, usuario: Usuario, datos: PerfilCambios) -> Usuario:
    cambios = datos.model_dump(exclude_unset=True)
    actual = cambios.pop("password_actual", None)
    cambia_correo = "email" in cambios and cambios["email"] != usuario.email.lower()
    if cambia_correo or "password_nueva" in cambios:
        # 422 y no 401: un 401 haría que la pantalla cerrara la sesión.
        if actual is None or not verificar_password(actual, usuario.password_hash):
            problema = (
                "Escribe tu contraseña actual."
                if actual is None
                else "La contraseña actual no es correcta."
            )
            raise ErrorApi(
                422,
                "VALIDACION_FALLIDA",
                "Los datos enviados no son válidos.",
                [{"campo": "password_actual", "problema": problema}],
            )
    if "password_nueva" in cambios:
        usuario.password_hash = hashear_password(cambios.pop("password_nueva"))
    for campo, valor in cambios.items():
        setattr(usuario, campo, valor)
    _guardar(sesion)
    return usuario
