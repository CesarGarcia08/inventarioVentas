"""Ayudas compartidas por los servicios de listados."""

from datetime import date, datetime, timedelta

from sqlalchemy import ColumnElement

from app.errores import ErrorApi
from app.schemas.comun import ID_MAXIMO, ZONA_PANAMA


def id_posible(id: int) -> bool:
    """Un id fuera del rango de INTEGER no puede existir: se trata como no encontrado."""
    return 1 <= id <= ID_MAXIMO


def contiene(columna: ColumnElement, texto: str) -> ColumnElement:
    """`columna` contiene `texto`, sin distinguir mayúsculas. `%`, `_` y `\\` valen como letras."""
    escapado = texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return columna.ilike(f"%{escapado}%", escape="\\")


def _inicio_del_dia(dia: date) -> datetime:
    return datetime(dia.year, dia.month, dia.day, tzinfo=ZONA_PANAMA)


def condiciones_de_dias(
    columna: ColumnElement, desde: date | None, hasta: date | None
) -> list[ColumnElement]:
    """Filtro por rango de días de Panamá, inclusivos. `desde > hasta`: 422 (campo `hasta`)."""
    if desde and hasta and desde > hasta:
        raise ErrorApi(
            422,
            "VALIDACION_FALLIDA",
            "Los datos enviados no son válidos.",
            [{"campo": "hasta", "problema": "No puede ser anterior a desde."}],
        )
    condiciones = []
    if desde:
        condiciones.append(columna >= _inicio_del_dia(desde))
    if hasta and hasta < date.max:  # el 31/12/9999 no tiene "día siguiente": sin límite superior
        condiciones.append(columna < _inicio_del_dia(hasta + timedelta(days=1)))
    return condiciones
