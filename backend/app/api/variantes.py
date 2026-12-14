"""Rutas de variantes (api.md, sección 5). Mismo criterio de respuestas que `productos.py`."""

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import UsuarioActual, requiere_rol
from app.errores import ErrorApi
from app.models import Rol
from app.schemas.catalogo import VarianteCambios, salida_variante
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.comun import Busqueda, IdFiltro, Pagina, Tamano
from app.services import variantes

router = APIRouter(prefix="/variantes", tags=["variantes"])

SoloAdmin = Depends(requiere_rol(Rol.ADMINISTRADOR))


@router.get("", response_model=None)
def listar(
    sesion: SesionDep,
    usuario: UsuarioActual,
    q: Busqueda = None,
    producto_id: IdFiltro = None,
    categoria_id: IdFiltro = None,
    con_stock: bool | None = None,
    stock_bajo: bool | None = None,
    pagina: Pagina = 1,
    tamano: Tamano = 20,
):
    es_admin = usuario.rol == Rol.ADMINISTRADOR.value
    if stock_bajo is not None and not es_admin:
        # El vendedor no puede usar el filtro, ni con `false` (api.md, sección 5).
        raise ErrorApi(403, "PERMISO_DENEGADO", "Tu rol no puede usar este filtro.")
    lista, total = variantes.listar_variantes(
        sesion,
        es_admin=es_admin,
        q=q,
        producto_id=producto_id,
        categoria_id=categoria_id,
        con_stock=con_stock,
        stock_bajo=stock_bajo,
        pagina=pagina,
        tamano=tamano,
    )
    return armar_pagina([salida_variante(v, es_admin) for v in lista], total, pagina, tamano)


@router.get("/{variante_id}", response_model=None)
def obtener(variante_id: int, sesion: SesionDep, usuario: UsuarioActual):
    es_admin = usuario.rol == Rol.ADMINISTRADOR.value
    return salida_variante(variantes.obtener_variante(sesion, variante_id, es_admin), es_admin)


@router.patch("/{variante_id}", dependencies=[SoloAdmin], response_model=None)
def actualizar(variante_id: int, datos: VarianteCambios, sesion: SesionDep):
    return salida_variante(variantes.actualizar_variante(sesion, variante_id, datos), es_admin=True)
