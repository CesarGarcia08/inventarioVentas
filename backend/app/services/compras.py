"""Compras (RN-10, RN-20): registran un documento y aumentan el stock, o no guardan nada."""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.errores import ErrorApi, no_encontrado
from app.models import Compra, DetalleCompra, Proveedor, TipoMovimiento
from app.schemas.compras import CompraCrear
from app.services import inventario
from app.services.comun import condiciones_de_dias, id_posible

# Lo más grande que cabe en `compras.total`, NUMERIC(12,2).
TOTAL_MAXIMO = Decimal("9999999999.99")


def _total(datos: CompraCrear) -> Decimal:
    """Suma de `cantidad × costo_unitario`. Si no cabe en la base, 422 (nunca un 500)."""
    total = sum((a.cantidad * a.costo_unitario for a in datos.articulos), Decimal(0))
    if total > TOTAL_MAXIMO:
        raise ErrorApi(
            422,
            "VALIDACION_FALLIDA",
            "Los datos enviados no son válidos.",
            [
                {
                    "campo": "articulos",
                    "problema": "El total de la compra supera el máximo permitido.",
                }
            ],
        )
    return total


def _consulta():
    return select(Compra).options(
        joinedload(Compra.proveedor),
        joinedload(Compra.usuario),
    )


def obtener_compra(sesion: Session, compra_id: int) -> Compra:
    compra = None
    if id_posible(compra_id):
        compra = sesion.scalars(
            _consulta()
            .where(Compra.id == compra_id)
            .options(joinedload(Compra.articulos).joinedload(DetalleCompra.variante))
            .execution_options(populate_existing=True)
        ).first()
    if compra is None:
        raise no_encontrado("compra", compra_id)
    return compra


def registrar_compra(sesion: Session, usuario_id: int, datos: CompraCrear) -> Compra:
    """Crea la compra, su detalle y un movimiento `entrada_compra` por artículo, todo junto.

    Cualquier error (proveedor o variante inexistente, stock fuera de rango, base) deshace la
    transacción completa: no queda compra, detalle, movimiento ni cambio de stock. Un proveedor
    inactivo sí puede recibir compras (la spec no lo prohíbe). No cambia `producto.precio_costo`.
    """
    try:
        if sesion.get(Proveedor, datos.proveedor_id) is None:
            raise no_encontrado("proveedor", datos.proveedor_id)
        total = _total(datos)
        # Bloquea las variantes (en orden de id) y da 404 si falta alguna, antes de crear nada.
        variantes = inventario.bloquear_variantes(sesion, [a.variante_id for a in datos.articulos])

        compra = Compra(
            proveedor_id=datos.proveedor_id,
            usuario_id=usuario_id,
            numero_documento=datos.numero_documento,
            notas=datos.notas,
            total=total,
            articulos=[
                DetalleCompra(
                    variante=variantes[a.variante_id],
                    cantidad=a.cantidad,
                    costo_unitario=a.costo_unitario,
                )
                for a in datos.articulos
            ],
        )
        sesion.add(compra)
        sesion.flush()  # da el id a la compra, que es el origen de los movimientos

        motivo = f"Compra #{compra.id}"
        inventario.aplicar_movimientos(
            sesion,
            usuario_id,
            [
                inventario.Cambio(
                    a.variante_id,
                    TipoMovimiento.ENTRADA_COMPRA,
                    a.cantidad,
                    motivo,
                    compra_id=compra.id,
                )
                for a in datos.articulos
            ],
        )
        sesion.commit()
    except BaseException:
        sesion.rollback()  # todo o nada, aunque quien llama siga usando la sesión
        raise
    return obtener_compra(sesion, compra.id)


def listar_compras(
    sesion: Session,
    *,
    proveedor_id: int | None,
    desde: date | None,
    hasta: date | None,
    pagina: int,
    tamano: int,
) -> tuple[list[Compra], int]:
    """Más recientes primero (`id` descendente). `desde` y `hasta`: días de Panamá, inclusivos."""
    condiciones = condiciones_de_dias(Compra.fecha, desde, hasta)
    if proveedor_id is not None:
        condiciones.append(Compra.proveedor_id == proveedor_id)
    total = sesion.scalar(select(func.count()).select_from(Compra).where(*condiciones))
    compras = sesion.scalars(
        _consulta()
        .where(*condiciones)
        .order_by(Compra.id.desc())
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(compras), total
