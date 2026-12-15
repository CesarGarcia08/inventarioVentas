"""Rutas de promociones (api.md, sección 8). Solo el administrador las gestiona (RN-02)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app import reloj
from app.database import SesionDep
from app.dependencias import requiere_rol
from app.models import Rol, Usuario
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.comun import Pagina, Tamano
from app.schemas.promociones import (
    PromocionCambios,
    PromocionCrear,
    PromocionSalida,
    salida_promocion,
)
from app.services import promociones

router = APIRouter(prefix="/promociones", tags=["promociones"])

Administrador = Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR))]
Vendedor = Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR, Rol.VENDEDOR))]


@router.get("/vigentes")
def vigentes(sesion: SesionDep, _: Vendedor) -> list[PromocionSalida]:
    hoy = reloj.hoy()
    return [salida_promocion(p, hoy) for p in promociones.promociones_vigentes(sesion, hoy)]


@router.get("", response_model=None)
def listar(
    sesion: SesionDep,
    _: Administrador,
    activa: bool | None = None,
    vigente: bool | None = None,
    pagina: Pagina = 1,
    tamano: Tamano = 20,
):
    hoy = reloj.hoy()
    lista, total = promociones.listar_promociones(
        sesion, hoy=hoy, activa=activa, vigente=vigente, pagina=pagina, tamano=tamano
    )
    items = [salida_promocion(p, hoy) for p in lista]
    return armar_pagina(items, total, pagina, tamano)


@router.post("", status_code=201)
def crear(datos: PromocionCrear, sesion: SesionDep, usuario: Administrador) -> PromocionSalida:
    promocion = promociones.crear_promocion(sesion, usuario.id, datos)
    return salida_promocion(promocion, reloj.hoy())


@router.patch("/{promocion_id}")
def actualizar(
    promocion_id: int, datos: PromocionCambios, sesion: SesionDep, _: Administrador
) -> PromocionSalida:
    promocion = promociones.actualizar_promocion(sesion, promocion_id, datos)
    return salida_promocion(promocion, reloj.hoy())
