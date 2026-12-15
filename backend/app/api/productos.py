"""Rutas de productos y de la creación de variantes (api.md, sección 5).

Las respuestas llevan `response_model=None` y devuelven el esquema de administrador o el de
vendedor ya armado: así FastAPI no vuelve a validar la respuesta contra otro esquema y no
puede agregar ni quitar `precio_costo` por su cuenta.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import UsuarioActual, requiere_rol
from app.models import Rol, Usuario
from app.schemas.catalogo import (
    ProductoCambios,
    ProductoCrear,
    VarianteCrear,
    salida_producto,
    salida_producto_detalle,
    salida_variante,
)
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.comun import Busqueda, IdFiltro, Pagina, Tamano
from app.services import productos, variantes

router = APIRouter(prefix="/productos", tags=["productos"])

SoloAdmin = Depends(requiere_rol(Rol.ADMINISTRADOR))


def _es_admin(usuario: UsuarioActual) -> bool:
    return usuario.rol == Rol.ADMINISTRADOR.value


@router.get("", response_model=None)
def listar(
    sesion: SesionDep,
    usuario: UsuarioActual,
    q: Busqueda = None,
    categoria_id: IdFiltro = None,
    activo: bool | None = None,  # solo lo respeta el administrador
    pagina: Pagina = 1,
    tamano: Tamano = 20,
):
    es_admin = _es_admin(usuario)
    lista, total = productos.listar_productos(
        sesion,
        es_admin=es_admin,
        q=q,
        categoria_id=categoria_id,
        activo=activo,
        pagina=pagina,
        tamano=tamano,
    )
    items = [salida_producto(p, es_admin) for p in lista]
    return armar_pagina(items, total, pagina, tamano)


@router.get("/{producto_id}", response_model=None)
def obtener(producto_id: int, sesion: SesionDep, usuario: UsuarioActual):
    es_admin = _es_admin(usuario)
    return salida_producto_detalle(
        productos.obtener_producto(sesion, producto_id, es_admin), es_admin
    )


@router.post("", status_code=201, dependencies=[SoloAdmin], response_model=None)
def crear(datos: ProductoCrear, sesion: SesionDep):
    return salida_producto(productos.crear_producto(sesion, datos), es_admin=True)


@router.patch("/{producto_id}", dependencies=[SoloAdmin], response_model=None)
def actualizar(producto_id: int, datos: ProductoCambios, sesion: SesionDep):
    return salida_producto(productos.actualizar_producto(sesion, producto_id, datos), es_admin=True)


@router.post("/{producto_id}/variantes", status_code=201, response_model=None)
def crear_variante(
    producto_id: int,
    datos: VarianteCrear,
    sesion: SesionDep,
    usuario: Annotated[Usuario, SoloAdmin],
):
    variante = variantes.crear_variante(sesion, producto_id, datos, usuario.id)
    return salida_variante(variante, es_admin=True)
