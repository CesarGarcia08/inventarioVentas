"""Rutas de M1: inicio de sesión y usuario actual."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import UsuarioActual, requiere_rol
from app.models import Rol, Usuario
from app.schemas.auth import LoginEntrada, LoginSalida, UsuarioSalida
from app.schemas.usuarios import PerfilCambios
from app.services import autenticacion, vendedores

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(datos: LoginEntrada, sesion: SesionDep) -> LoginSalida:
    return autenticacion.iniciar_sesion(sesion, datos.email, datos.password)


@router.get("/yo")
def yo(usuario: UsuarioActual) -> UsuarioSalida:
    return UsuarioSalida.model_validate(usuario)


@router.patch("/yo")
def cambiar_perfil(
    datos: PerfilCambios,
    sesion: SesionDep,
    usuario: Annotated[Usuario, Depends(requiere_rol(Rol.ADMINISTRADOR))],
) -> UsuarioSalida:
    return UsuarioSalida.model_validate(vendedores.actualizar_perfil(sesion, usuario, datos))
