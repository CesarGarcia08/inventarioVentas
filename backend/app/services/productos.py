"""Productos (RN-06, RN-08, RN-09)."""

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.errores import ErrorApi, no_encontrado
from app.models import Categoria, Producto, Variante
from app.schemas.catalogo import ProductoCambios, ProductoCrear
from app.services.comun import contiene, id_posible


def _validar_precios(precio_costo: Decimal, precio_venta: Decimal) -> None:
    if precio_venta < precio_costo:
        raise ErrorApi(
            422,
            "VALIDACION_FALLIDA",
            "Los datos enviados no son válidos.",
            [{"campo": "precio_venta", "problema": "No puede ser menor que el precio de costo."}],
        )


def _exigir_categoria(sesion: Session, categoria_id: int) -> None:
    if not id_posible(categoria_id) or sesion.get(Categoria, categoria_id) is None:
        raise no_encontrado("categoria", categoria_id)


def listar_productos(
    sesion: Session,
    *,
    es_admin: bool,
    q: str | None,
    categoria_id: int | None,
    activo: bool | None,
    pagina: int,
    tamano: int,
) -> tuple[list[Producto], int]:
    condiciones = []
    if not es_admin:
        condiciones.append(Producto.activo.is_(True))  # el vendedor solo ve activos (RN-08)
    elif activo is not None:
        condiciones.append(Producto.activo.is_(activo))
    if q:
        condiciones.append(contiene(Producto.nombre, q))
    if categoria_id is not None:
        condiciones.append(Producto.categoria_id == categoria_id)

    total = sesion.scalar(select(func.count()).select_from(Producto).where(*condiciones))
    productos = sesion.scalars(
        select(Producto)
        .where(*condiciones)
        .options(joinedload(Producto.categoria))
        .order_by(Producto.nombre, Producto.id)
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(productos), total


def obtener_producto(sesion: Session, producto_id: int, es_admin: bool) -> Producto:
    """Producto con sus variantes. Para el vendedor, uno inactivo es igual que uno inexistente."""
    producto = None
    if id_posible(producto_id):
        producto = sesion.scalars(
            select(Producto)
            .where(Producto.id == producto_id)
            .options(
                joinedload(Producto.categoria),
                selectinload(Producto.variantes).joinedload(Variante.producto),
            )
        ).first()
    if producto is None or (not es_admin and not producto.activo):
        raise no_encontrado("producto", producto_id)
    return producto


def crear_producto(sesion: Session, datos: ProductoCrear) -> Producto:
    _exigir_categoria(sesion, datos.categoria_id)
    _validar_precios(datos.precio_costo, datos.precio_venta)
    producto = Producto(**datos.model_dump())
    sesion.add(producto)
    sesion.commit()
    return producto


def actualizar_producto(sesion: Session, producto_id: int, datos: ProductoCambios) -> Producto:
    producto = (
        sesion.get(Producto, producto_id, with_for_update=True) if id_posible(producto_id) else None
    )
    if producto is None:
        raise no_encontrado("producto", producto_id)

    cambios = datos.model_dump(exclude_unset=True)  # solo lo que se envió
    if "categoria_id" in cambios:
        _exigir_categoria(sesion, cambios["categoria_id"])
    # El precio se valida con el resultado final: lo nuevo junto con lo ya guardado.
    _validar_precios(
        cambios.get("precio_costo", producto.precio_costo),
        cambios.get("precio_venta", producto.precio_venta),
    )
    for campo, valor in cambios.items():
        setattr(producto, campo, valor)
    producto.actualizado_en = func.now()
    sesion.commit()
    sesion.refresh(producto)
    return producto
