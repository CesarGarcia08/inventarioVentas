"""Rutas de categorías (api.md, sección 5)."""

from fastapi import APIRouter, Depends

from app.database import SesionDep
from app.dependencias import UsuarioActual, requiere_rol
from app.models import Rol
from app.schemas.catalogo import CategoriaCambios, CategoriaCrear, CategoriaSalida
from app.services import categorias

router = APIRouter(prefix="/categorias", tags=["categorias"])

SoloAdmin = Depends(requiere_rol(Rol.ADMINISTRADOR))


@router.get("")
def listar(sesion: SesionDep, _: UsuarioActual) -> list[CategoriaSalida]:
    return [CategoriaSalida.model_validate(c) for c in categorias.listar_categorias(sesion)]


@router.post("", status_code=201, dependencies=[SoloAdmin])
def crear(datos: CategoriaCrear, sesion: SesionDep) -> CategoriaSalida:
    return CategoriaSalida.model_validate(categorias.crear_categoria(sesion, datos.nombre))


@router.patch("/{categoria_id}", dependencies=[SoloAdmin])
def actualizar(categoria_id: int, datos: CategoriaCambios, sesion: SesionDep) -> CategoriaSalida:
    categoria = categorias.actualizar_categoria(sesion, categoria_id, datos.nombre)
    return CategoriaSalida.model_validate(categoria)
