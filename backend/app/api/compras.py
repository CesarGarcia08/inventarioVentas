"""Rutas de compras (api.md, sección 6). Solo el administrador (RN-02)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import requiere_rol
from app.models import Rol, Usuario
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.compras import CompraCrear, CompraResumen, CompraSalida
from app.schemas.comun import IdFiltro, Pagina, Tamano
from app.services import compras

router = APIRouter(prefix="/compras", tags=["compras"])

Admin = Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR))]


@router.get("", response_model=None)
def listar(
    sesion: SesionDep,
    _: Admin,
    proveedor_id: IdFiltro = None,
    desde: date | None = None,
    hasta: date | None = None,
    pagina: Pagina = 1,
    tamano: Tamano = 20,
):
    lista, total = compras.listar_compras(
        sesion,
        proveedor_id=proveedor_id,
        desde=desde,
        hasta=hasta,
        pagina=pagina,
        tamano=tamano,
    )
    items = [CompraResumen.model_validate(c) for c in lista]
    return armar_pagina(items, total, pagina, tamano)


@router.post("", status_code=201)
def crear(datos: CompraCrear, sesion: SesionDep, usuario: Admin) -> CompraSalida:
    return CompraSalida.model_validate(compras.registrar_compra(sesion, usuario.id, datos))


@router.get("/{compra_id}")
def obtener(compra_id: int, sesion: SesionDep, _: Admin) -> CompraSalida:
    return CompraSalida.model_validate(compras.obtener_compra(sesion, compra_id))
