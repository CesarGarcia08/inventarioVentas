"""Rutas de inventario (api.md, sección 9). Solo el administrador (RN-02)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import requiere_rol
from app.models import Rol, TipoMovimiento, Usuario
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.comun import IdFiltro, Pagina, Tamano
from app.schemas.inventario import AjusteCrear, AjusteSalida, MovimientoSalida
from app.services import inventario

router = APIRouter(prefix="/inventario", tags=["inventario"])

Admin = Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR))]


@router.get("/movimientos", response_model=None)
def listar_movimientos(
    sesion: SesionDep,
    _: Admin,
    variante_id: IdFiltro = None,
    tipo: TipoMovimiento | None = None,
    usuario_id: IdFiltro = None,
    desde: date | None = None,
    hasta: date | None = None,
    pagina: Pagina = 1,
    tamano: Tamano = 20,
):
    lista, total = inventario.listar_movimientos(
        sesion,
        variante_id=variante_id,
        tipo=tipo,
        usuario_id=usuario_id,
        desde=desde,
        hasta=hasta,
        pagina=pagina,
        tamano=tamano,
    )
    items = [MovimientoSalida.model_validate(m) for m in lista]
    return armar_pagina(items, total, pagina, tamano)


@router.post("/ajustes", status_code=201, response_model=None)
def crear_ajuste(datos: AjusteCrear, sesion: SesionDep, usuario: Admin):
    movimiento = inventario.ajustar_inventario(sesion, usuario.id, datos)
    sesion.commit()  # el servicio no confirma: lo hace quien lo llama
    return AjusteSalida(
        movimiento=MovimientoSalida.model_validate(movimiento), stock=movimiento.stock_resultante
    )
