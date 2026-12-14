"""Rutas de M1: inicio de sesión y usuario actual."""

from fastapi import APIRouter

from app.database import SesionDep
from app.dependencias import UsuarioActual
from app.schemas.auth import LoginEntrada, LoginSalida, UsuarioSalida
from app.services import autenticacion

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(datos: LoginEntrada, sesion: SesionDep) -> LoginSalida:
    return autenticacion.iniciar_sesion(sesion, datos.email, datos.password)


@router.get("/yo")
def yo(usuario: UsuarioActual) -> UsuarioSalida:
    return UsuarioSalida.model_validate(usuario)
