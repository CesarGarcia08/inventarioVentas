"""Rutas de proveedores (api.md, sección 6). Solo el administrador (RN-02)."""

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import requiere_rol
from app.models import Rol
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.compras import ProveedorCambios, ProveedorCrear, ProveedorSalida
from app.schemas.comun import Pagina, Tamano
from app.services import proveedores

router = APIRouter(
    prefix="/proveedores",
    tags=["proveedores"],
    dependencies=[Depends(requiere_rol(Rol.ADMINISTRADOR))],
)


@router.get("", response_model=None)
def listar(sesion: SesionDep, activo: bool | None = None, pagina: Pagina = 1, tamano: Tamano = 20):
    lista, total = proveedores.listar_proveedores(
        sesion, activo=activo, pagina=pagina, tamano=tamano
    )
    items = [ProveedorSalida.model_validate(p) for p in lista]
    return armar_pagina(items, total, pagina, tamano)


@router.post("", status_code=201)
def crear(datos: ProveedorCrear, sesion: SesionDep) -> ProveedorSalida:
    return ProveedorSalida.model_validate(proveedores.crear_proveedor(sesion, datos))


@router.patch("/{proveedor_id}")
def actualizar(proveedor_id: int, datos: ProveedorCambios, sesion: SesionDep) -> ProveedorSalida:
    proveedor = proveedores.actualizar_proveedor(sesion, proveedor_id, datos)
    return ProveedorSalida.model_validate(proveedor)
