"""Categorías (RN-02, api.md sección 5)."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errores import ErrorApi, no_encontrado
from app.models import Categoria
from app.services.comun import id_posible

_INDICE_NOMBRE = "uq_categorias_nombre_minuscula"


def _guardar(sesion: Session) -> None:
    """Confirma. La base garantiza la unicidad, incluso si dos solicitudes compiten."""
    try:
        sesion.commit()
    except IntegrityError as error:
        sesion.rollback()
        if getattr(error.orig.diag, "constraint_name", None) != _INDICE_NOMBRE:
            raise
        raise ErrorApi(409, "NOMBRE_DUPLICADO", "Ya existe una categoría con ese nombre.") from None


def listar_categorias(sesion: Session) -> list[Categoria]:
    return list(
        sesion.scalars(select(Categoria).order_by(func.lower(Categoria.nombre), Categoria.id))
    )


def crear_categoria(sesion: Session, nombre: str) -> Categoria:
    categoria = Categoria(nombre=nombre)
    sesion.add(categoria)
    _guardar(sesion)
    return categoria


def actualizar_categoria(sesion: Session, categoria_id: int, nombre: str) -> Categoria:
    categoria = sesion.get(Categoria, categoria_id) if id_posible(categoria_id) else None
    if categoria is None:
        raise no_encontrado("categoria", categoria_id)
    categoria.nombre = nombre
    _guardar(sesion)
    return categoria
