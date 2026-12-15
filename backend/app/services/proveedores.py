"""Proveedores (RN-02, api.md sección 6)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errores import no_encontrado
from app.models import Proveedor
from app.schemas.compras import ProveedorCambios, ProveedorCrear
from app.services.comun import id_posible


def listar_proveedores(
    sesion: Session, *, activo: bool | None, pagina: int, tamano: int
) -> tuple[list[Proveedor], int]:
    condiciones = [] if activo is None else [Proveedor.activo.is_(activo)]
    total = sesion.scalar(select(func.count()).select_from(Proveedor).where(*condiciones))
    proveedores = sesion.scalars(
        select(Proveedor)
        .where(*condiciones)
        .order_by(func.lower(Proveedor.nombre), Proveedor.id)
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(proveedores), total


def crear_proveedor(sesion: Session, datos: ProveedorCrear) -> Proveedor:
    proveedor = Proveedor(**datos.model_dump())
    sesion.add(proveedor)
    sesion.commit()
    return proveedor


def actualizar_proveedor(sesion: Session, proveedor_id: int, datos: ProveedorCambios) -> Proveedor:
    proveedor = (
        sesion.get(Proveedor, proveedor_id, with_for_update=True)
        if id_posible(proveedor_id)
        else None
    )
    if proveedor is None:
        raise no_encontrado("proveedor", proveedor_id)
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(proveedor, campo, valor)
    sesion.commit()
    return proveedor
