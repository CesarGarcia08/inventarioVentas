"""Rutas de reportes (api.md, sección 10). Solo el administrador (RN-02, RN-24)."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.database import SesionDep
from app.dependencias import requiere_rol
from app.models import Rol, Usuario
from app.schemas.comun import IdFiltro
from app.schemas.reportes import Ganancia, ValorInventario, VentasPorDia, salida_mas_vendidos
from app.services import reportes

router = APIRouter(prefix="/reportes", tags=["reportes"])

Administrador = Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR))]

Limite = Annotated[int, Query(ge=1, le=reportes.LIMITE_MAXIMO)]


@router.get("/ventas-por-dia", response_model=None)
def ventas_por_dia(sesion: SesionDep, _: Administrador, desde: date, hasta: date):
    return VentasPorDia.model_validate(reportes.ventas_por_dia(sesion, desde, hasta))


@router.get("/mas-vendidos", response_model=None)
def mas_vendidos(
    sesion: SesionDep,
    _: Administrador,
    desde: date,
    hasta: date,
    agrupar_por: Literal["producto", "talla"] = "producto",
    categoria_id: IdFiltro = None,
    limite: Limite = reportes.LIMITE_DEFECTO,
):
    return salida_mas_vendidos(
        reportes.mas_vendidos(sesion, desde, hasta, agrupar_por, categoria_id, limite)
    )


@router.get("/ganancia", response_model=None)
def ganancia(
    sesion: SesionDep,
    _: Administrador,
    desde: date,
    hasta: date,
    limite: Limite = reportes.LIMITE_DEFECTO,
):
    return Ganancia.model_validate(reportes.ganancia(sesion, desde, hasta, limite))


@router.get("/valor-inventario", response_model=None)
def valor_inventario(sesion: SesionDep, _: Administrador):
    return ValorInventario.model_validate(reportes.valor_inventario(sesion))
