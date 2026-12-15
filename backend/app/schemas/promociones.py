"""Esquemas de M5: promociones (api.md, sección 8)."""

import re
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.models import Promocion
from app.schemas.catalogo import CategoriaSalida
from app.schemas.comun import Cambios, DineroSalida, Entrada, IdEntrada, texto_obligatorio

NombrePromocion = texto_obligatorio(100)

# Porcentaje como texto ("10", "12.5", "100.00"), hasta 2 decimales. No se aceptan números JSON.
_PORCENTAJE = re.compile(r"[0-9]{1,3}(\.[0-9]{1,2})?")


def _a_porcentaje(valor: object) -> Decimal:
    if not isinstance(valor, str):
        raise ValueError('El porcentaje se envía como texto, por ejemplo "10.00".')
    texto = valor.strip()
    if not _PORCENTAJE.fullmatch(texto):
        raise ValueError("Use un porcentaje con hasta 2 decimales, por ejemplo 10.00.")
    return Decimal(texto)


# Mayor que 0 y como máximo 100 (RN-17).
Porcentaje = Annotated[Decimal, BeforeValidator(_a_porcentaje), Field(gt=0, le=100)]
_FECHA = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _a_fecha(valor: object) -> date:
    # Solo `YYYY-MM-DD`: ni enteros (marcas de tiempo) ni fechas con hora.
    if not isinstance(valor, str) or not _FECHA.fullmatch(valor.strip()):
        raise ValueError("Use una fecha con el formato AAAA-MM-DD, por ejemplo 2026-12-31.")
    try:
        return date.fromisoformat(valor.strip())
    except ValueError:
        raise ValueError("La fecha no existe en el calendario.") from None


Fecha = Annotated[date, BeforeValidator(_a_fecha)]


# ---------- Entrada ----------


class PromocionCrear(Entrada):
    nombre: NombrePromocion
    descuento_pct: Porcentaje
    fecha_inicio: Fecha
    fecha_fin: Fecha
    categoria_id: IdEntrada | None = None  # sin categoría: toda la tienda (temporada)


class PromocionCambios(Cambios):
    nombre: NombrePromocion = None
    descuento_pct: Porcentaje = None
    fecha_inicio: Fecha = None
    fecha_fin: Fecha = None
    categoria_id: IdEntrada | None = None  # `null` la vuelve promoción de temporada
    activa: Annotated[bool, Field(strict=True)] = None


# ---------- Salida ----------


class PromocionSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    descuento_pct: DineroSalida
    fecha_inicio: date
    fecha_fin: date
    categoria: CategoriaSalida | None
    activa: bool
    vigente: bool


def salida_promocion(promocion: Promocion, hoy: date) -> PromocionSalida:
    """`vigente` se calcula con el "hoy" que recibe: toda una respuesta usa el mismo día."""
    return PromocionSalida(
        id=promocion.id,
        nombre=promocion.nombre,
        descuento_pct=promocion.descuento_pct,
        fecha_inicio=promocion.fecha_inicio,
        fecha_fin=promocion.fecha_fin,
        categoria=CategoriaSalida.model_validate(promocion.categoria)
        if promocion.categoria
        else None,
        activa=promocion.activa,
        vigente=promocion.vigente_el(hoy),
    )
