"""Rutas de ventas (api.md, sección 7). Administrador y vendedor (RN-02); el vendedor sin costos."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import requiere_rol
from app.models import Rol, Usuario
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.comun import IdFiltro, Pagina, Tamano
from app.schemas.ventas import (
    VentaCrear,
    VentaResumen,
    salida_calculo,
    salida_detalle,
)
from app.services import ventas

router = APIRouter(prefix="/ventas", tags=["ventas"])

Vendedor = Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR, Rol.VENDEDOR))]


def _es_admin(usuario: Usuario) -> bool:
    return usuario.rol == Rol.ADMINISTRADOR.value


@router.get("", response_model=None)
def listar(
    sesion: SesionDep,
    _: Vendedor,
    desde: date | None = None,
    hasta: date | None = None,
    usuario_id: IdFiltro = None,
    pagina: Pagina = 1,
    tamano: Tamano = 20,
):
    lista, total = ventas.listar_ventas(
        sesion, desde=desde, hasta=hasta, usuario_id=usuario_id, pagina=pagina, tamano=tamano
    )
    items = [VentaResumen.model_validate(v) for v in lista]
    return armar_pagina(items, total, pagina, tamano)


# Debe ir antes de `/{venta_id}`: así `calcular` no se confunde con un id.
@router.post("/calcular", response_model=None)
def calcular(datos: VentaCrear, sesion: SesionDep, usuario: Vendedor):
    return salida_calculo(ventas.calcular_venta(sesion, usuario, datos), _es_admin(usuario))


@router.post("", status_code=201, response_model=None)
def crear(datos: VentaCrear, sesion: SesionDep, usuario: Vendedor):
    return salida_detalle(ventas.registrar_venta(sesion, usuario, datos), _es_admin(usuario))


@router.get("/{venta_id}", response_model=None)
def obtener(venta_id: int, sesion: SesionDep, usuario: Vendedor):
    return salida_detalle(ventas.obtener_venta(sesion, venta_id), _es_admin(usuario))
