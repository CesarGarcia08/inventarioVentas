"""Rutas de gestión de vendedores (api.md, sección 4). Solo el administrador (RN-02)."""

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import requiere_rol
from app.models import Rol
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.comun import Pagina, Tamano
from app.schemas.usuarios import VendedorCambios, VendedorCrear, VendedorSalida
from app.services import vendedores

router = APIRouter(
    prefix="/vendedores",
    tags=["vendedores"],
    dependencies=[Depends(requiere_rol(Rol.ADMINISTRADOR))],
)


@router.get("", response_model=None)
def listar(sesion: SesionDep, activo: bool | None = None, pagina: Pagina = 1, tamano: Tamano = 20):
    lista, total = vendedores.listar_vendedores(sesion, activo=activo, pagina=pagina, tamano=tamano)
    items = [VendedorSalida.model_validate(v) for v in lista]
    return armar_pagina(items, total, pagina, tamano)


@router.post("", status_code=201)
def crear(datos: VendedorCrear, sesion: SesionDep) -> VendedorSalida:
    return VendedorSalida.model_validate(vendedores.crear_vendedor(sesion, datos))


@router.get("/{vendedor_id}")
def obtener(vendedor_id: int, sesion: SesionDep) -> VendedorSalida:
    return VendedorSalida.model_validate(vendedores.obtener_vendedor(sesion, vendedor_id))


@router.patch("/{vendedor_id}")
def actualizar(vendedor_id: int, datos: VendedorCambios, sesion: SesionDep) -> VendedorSalida:
    return VendedorSalida.model_validate(vendedores.actualizar_vendedor(sesion, vendedor_id, datos))


@router.delete("/{vendedor_id}", status_code=204)
def eliminar(vendedor_id: int, sesion: SesionDep) -> None:
    vendedores.eliminar_vendedor(sesion, vendedor_id)
