"""Ayudas compartidas por los servicios de listados."""

from sqlalchemy import ColumnElement

from app.schemas.comun import ID_MAXIMO


def id_posible(id: int) -> bool:
    """Un id fuera del rango de INTEGER no puede existir: se trata como no encontrado."""
    return 1 <= id <= ID_MAXIMO


def contiene(columna: ColumnElement, texto: str) -> ColumnElement:
    """`columna` contiene `texto`, sin distinguir mayúsculas. `%`, `_` y `\\` valen como letras."""
    escapado = texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return columna.ilike(f"%{escapado}%", escape="\\")
