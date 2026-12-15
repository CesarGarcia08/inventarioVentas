"""Rutas de devoluciones (api.md, sección 7). Administrador y vendedor (RN-02), sin costos."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import requiere_rol
from app.models import Rol, Usuario
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.comun import IdFiltro, Pagina, Tamano
from app.schemas.devoluciones import DevolucionCrear, DevolucionDetalle, DevolucionResumen
from app.services import devoluciones

router = APIRouter(prefix="/devoluciones", tags=["devoluciones"])

Vendedor = Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR, Rol.VENDEDOR))]


@router.get("", response_model=None)
def listar(
    sesion: SesionDep,
    _: Vendedor,
    venta_id: IdFiltro = None,
    pagina: Pagina = 1,
    tamano: Tamano = 20,
):
    lista, total = devoluciones.listar_devoluciones(
        sesion, venta_id=venta_id, pagina=pagina, tamano=tamano
    )
    items = [DevolucionResumen.model_validate(d) for d in lista]
    return armar_pagina(items, total, pagina, tamano)


@router.post("", status_code=201, response_model=None)
def crear(datos: DevolucionCrear, sesion: SesionDep, usuario: Vendedor):
    return DevolucionDetalle.model_validate(
        devoluciones.registrar_devolucion(sesion, usuario, datos)
    )


@router.get("/{devolucion_id}", response_model=None)
def obtener(devolucion_id: int, sesion: SesionDep, _: Vendedor):
    return DevolucionDetalle.model_validate(devoluciones.obtener_devolucion(sesion, devolucion_id))
