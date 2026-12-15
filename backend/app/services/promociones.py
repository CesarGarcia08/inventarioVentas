"""Promociones (RN-17, RN-18, api.md sección 8). Solo el administrador las crea y edita."""

from collections.abc import Sequence
from datetime import date

from sqlalchemy import ColumnElement, and_, func, not_, select
from sqlalchemy.orm import Session, joinedload

from app.errores import ErrorApi, no_encontrado
from app.models import Promocion
from app.schemas.promociones import PromocionCambios, PromocionCrear
from app.services.comun import id_posible
from app.services.productos import exigir_categoria


def _vigente(hoy: date) -> ColumnElement[bool]:
    """La condición de RN-17 en SQL: activa y `fecha_inicio <= hoy <= fecha_fin`."""
    return and_(
        Promocion.activa.is_(True), Promocion.fecha_inicio <= hoy, Promocion.fecha_fin >= hoy
    )


def _validar_fechas(fecha_inicio: date, fecha_fin: date) -> None:
    if fecha_fin < fecha_inicio:
        raise ErrorApi(
            422,
            "VALIDACION_FALLIDA",
            "Los datos enviados no son válidos.",
            [{"campo": "fecha_fin", "problema": "No puede ser anterior a fecha_inicio."}],
        )


def promociones_vigentes(sesion: Session, hoy: date) -> list[Promocion]:
    """Las vigentes en `hoy`, en una sola consulta; la de mayor descuento primero (RN-18)."""
    return list(
        sesion.scalars(
            select(Promocion)
            .where(_vigente(hoy))
            .options(joinedload(Promocion.categoria))
            .order_by(Promocion.descuento_pct.desc(), Promocion.id)
            .execution_options(populate_existing=True)
        )
    )


def mejor_promocion(vigentes: Sequence[Promocion], categoria_id: int) -> Promocion | None:
    """RN-17 y RN-18: entre las que cubren la categoría o toda la tienda, la de mayor
    `descuento_pct`; en un empate, la de menor `id`. No se acumulan.
    """
    candidatas = [p for p in vigentes if p.categoria_id in (None, categoria_id)]
    return min(candidatas, key=lambda p: (-p.descuento_pct, p.id), default=None)


def listar_promociones(
    sesion: Session,
    *,
    hoy: date,
    activa: bool | None,
    vigente: bool | None,
    pagina: int,
    tamano: int,
) -> tuple[list[Promocion], int]:
    """Más recientes primero (`id` descendente)."""
    condiciones = []
    if activa is not None:
        condiciones.append(Promocion.activa.is_(activa))
    if vigente is not None:
        condiciones.append(_vigente(hoy) if vigente else not_(_vigente(hoy)))
    total = sesion.scalar(select(func.count()).select_from(Promocion).where(*condiciones))
    lista = sesion.scalars(
        select(Promocion)
        .where(*condiciones)
        .options(joinedload(Promocion.categoria))
        .order_by(Promocion.id.desc())
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(lista), total


def _con_categoria(sesion: Session, promocion_id: int) -> Promocion:
    return sesion.scalars(
        select(Promocion)
        .where(Promocion.id == promocion_id)
        .options(joinedload(Promocion.categoria))
        .execution_options(populate_existing=True)
    ).one()


def crear_promocion(sesion: Session, creado_por: int, datos: PromocionCrear) -> Promocion:
    if datos.categoria_id is not None:
        exigir_categoria(sesion, datos.categoria_id)
    _validar_fechas(datos.fecha_inicio, datos.fecha_fin)
    promocion = Promocion(**datos.model_dump(), creado_por=creado_por)
    sesion.add(promocion)
    sesion.commit()
    return _con_categoria(sesion, promocion.id)


def actualizar_promocion(sesion: Session, promocion_id: int, datos: PromocionCambios) -> Promocion:
    promocion = (
        sesion.get(Promocion, promocion_id, with_for_update=True)
        if id_posible(promocion_id)
        else None
    )
    if promocion is None:
        raise no_encontrado("promocion", promocion_id)

    cambios = datos.model_dump(exclude_unset=True)
    if cambios.get("categoria_id") is not None:
        exigir_categoria(sesion, cambios["categoria_id"])
    # Las fechas se validan con el resultado final: lo nuevo junto con lo ya guardado.
    _validar_fechas(
        cambios.get("fecha_inicio", promocion.fecha_inicio),
        cambios.get("fecha_fin", promocion.fecha_fin),
    )
    for campo, valor in cambios.items():
        setattr(promocion, campo, valor)
    sesion.commit()
    return _con_categoria(sesion, promocion.id)
