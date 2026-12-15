"""Variantes (RN-04, RN-05, RN-07)."""

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, contains_eager, joinedload

from app.errores import ErrorApi, no_encontrado
from app.models import Producto, TipoMovimiento, Variante
from app.schemas.catalogo import VarianteCambios, VarianteCrear
from app.services import alertas, inventario
from app.services.comun import contiene, id_posible

_INDICE_SKU = "uq_variantes_sku"
_INDICE_COMBINACION = "uq_variantes_producto_talla_color_minuscula"


def _enviar(sesion: Session, sku: str, variante_id: int | None) -> None:
    """Envía la variante a la base, sin confirmar la transacción.

    Las dos reglas de unicidad las garantiza la base, aunque dos solicitudes compitan.
    Si chocan el SKU y la combinación a la vez, siempre se responde `SKU_DUPLICADO`.
    """
    try:
        sesion.flush()  # aquí la base comprueba los índices únicos
    except IntegrityError as error:
        sesion.rollback()
        indice = getattr(error.orig.diag, "constraint_name", None)
        if indice not in (_INDICE_SKU, _INDICE_COMBINACION):
            raise
        otro_con_el_sku = sesion.scalar(
            select(Variante.id).where(Variante.sku == sku, Variante.id != (variante_id or 0))
        )
        if indice == _INDICE_SKU or otro_con_el_sku:
            raise ErrorApi(409, "SKU_DUPLICADO", "Ya existe una variante con ese SKU.") from None
        raise ErrorApi(
            409,
            "VARIANTE_DUPLICADA",
            "Ya existe esa talla y color para el producto.",
        ) from None


def listar_variantes(
    sesion: Session,
    *,
    es_admin: bool,
    q: str | None,
    producto_id: int | None,
    categoria_id: int | None,
    con_stock: bool | None,
    stock_bajo: bool | None,
    pagina: int,
    tamano: int,
) -> tuple[list[Variante], int]:
    condiciones = []
    if not es_admin:
        condiciones.append(Producto.activo.is_(True))  # variantes de productos inactivos: ocultas
    if q:
        condiciones.append(or_(contiene(Variante.sku, q), contiene(Producto.nombre, q)))
    if producto_id is not None:
        condiciones.append(Variante.producto_id == producto_id)
    if categoria_id is not None:
        condiciones.append(Producto.categoria_id == categoria_id)
    if con_stock is not None:
        condiciones.append(Variante.stock > 0 if con_stock else Variante.stock == 0)
    if stock_bajo is not None:
        condiciones.append(
            Variante.stock <= Variante.stock_minimo
            if stock_bajo
            else Variante.stock > Variante.stock_minimo
        )

    total = sesion.scalar(
        select(func.count()).select_from(Variante).join(Variante.producto).where(*condiciones)
    )
    variantes = sesion.scalars(
        select(Variante)
        .join(Variante.producto)
        .where(*condiciones)
        .options(contains_eager(Variante.producto).joinedload(Producto.categoria))
        .order_by(Variante.sku, Variante.id)
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(variantes), total


def obtener_variante(sesion: Session, variante_id: int, es_admin: bool) -> Variante:
    """Para el vendedor, la variante de un producto inactivo es igual que una inexistente."""
    variante = None
    if id_posible(variante_id):
        variante = sesion.scalars(
            select(Variante)
            .where(Variante.id == variante_id)
            .options(joinedload(Variante.producto).joinedload(Producto.categoria))
        ).first()
    if variante is None or (not es_admin and not variante.producto.activo):
        raise no_encontrado("variante", variante_id)
    return variante


def crear_variante(
    sesion: Session, producto_id: int, datos: VarianteCrear, usuario_id: int
) -> Variante:
    """Con `stock_inicial > 0`, la variante y su movimiento inicial se guardan juntas."""
    producto = sesion.get(Producto, producto_id) if id_posible(producto_id) else None
    if producto is None:
        raise no_encontrado("producto", producto_id)
    campos = datos.model_dump(exclude={"stock_inicial"})
    variante = Variante(producto=producto, stock=0, **campos)
    sesion.add(variante)
    _enviar(sesion, datos.sku, None)  # la variante ya tiene id, pero aún no se confirma
    if datos.stock_inicial > 0:
        cambio = inventario.Cambio(
            variante.id,
            TipoMovimiento.INVENTARIO_INICIAL,
            datos.stock_inicial,
            "Inventario inicial",
        )
        inventario.aplicar_movimientos(sesion, usuario_id, [cambio])
    sesion.commit()
    return variante


def actualizar_variante(sesion: Session, variante_id: int, datos: VarianteCambios) -> Variante:
    variante = (
        sesion.get(Variante, variante_id, with_for_update=True) if id_posible(variante_id) else None
    )
    if variante is None:
        raise no_encontrado("variante", variante_id)
    minimo_anterior = variante.stock_minimo
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(variante, campo, valor)
    _enviar(sesion, variante.sku, variante_id)
    if variante.stock_minimo != minimo_anterior:
        # RN-23: cambiar el mínimo re-evalúa la alerta, con la variante ya bloqueada.
        alertas.evaluar(sesion, [variante])
    sesion.commit()
    return variante
