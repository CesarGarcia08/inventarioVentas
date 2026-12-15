"""Rutas de alertas de stock (api.md, sección 10). Solo el administrador (RN-02, RN-23)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import requiere_rol
from app.models import Rol, Usuario
from app.schemas.alertas import salida_alerta
from app.schemas.catalogo import pagina as armar_pagina
from app.schemas.comun import Pagina, Tamano
from app.services import alertas

router = APIRouter(prefix="/alertas-stock", tags=["alertas"])

Admin = Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR))]


@router.get("", response_model=None)
def listar(
    sesion: SesionDep,
    _: Admin,
    estado: Literal["abiertas", "todas"] = "abiertas",
    pagina: Pagina = 1,
    tamano: Tamano = 20,
):
    lista, total = alertas.listar_alertas(
        sesion, solo_abiertas=estado == "abiertas", pagina=pagina, tamano=tamano
    )
    return armar_pagina([salida_alerta(a) for a in lista], total, pagina, tamano)
