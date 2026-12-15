"""Devoluciones (RN-15, RN-16, RN-20, RN-22): reingresan stock y registran un reembolso, o nada.

El cálculo del reembolso (RN-15) vive en una función pura sobre `Decimal`, sin base de datos.
Siempre usa los valores congelados de la venta (RN-13), nunca el catálogo actual.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, localcontext

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.errores import ErrorApi, no_encontrado
from app.models import DetalleDevolucion, DetalleVenta, Devolucion, TipoMovimiento, Usuario, Venta
from app.schemas.devoluciones import DevolucionCrear
from app.services import inventario
from app.services.comun import id_posible
from app.services.ventas import redondear

_CIEN = Decimal(100)


# ---------- Cálculo (RN-15): funciones puras ----------


@dataclass(frozen=True)
class LineaVendida:
    """Una línea de la venta con lo ya devuelto de ella, antes de esta devolución."""

    detalle_venta_id: int
    vendida: int
    importe_neto: Decimal  # congelado al vender (RN-13)
    ya_devuelta: int
    base_ya_reembolsada: Decimal


@dataclass(frozen=True)
class Reembolso:
    monto_base: Decimal
    monto_itbms: Decimal
    monto_reembolso: Decimal
    base_por_linea: dict[int, Decimal]  # solo las líneas que se devuelven ahora


def base_acumulada(importe_neto: Decimal, devuelta: int, vendida: int) -> Decimal:
    """`redondear(importe_neto × devuelta / vendida)`, con precisión de sobra para no errar el
    medio centavo (el cociente exacto nunca queda a menos de 1e-12 de un medio centavo)."""
    with localcontext() as contexto:
        contexto.prec = 60
        return redondear(importe_neto * devuelta / vendida)


def calcular_reembolso(
    lineas: Sequence[LineaVendida],
    pedido: Mapping[int, int],
    itbms_pct: Decimal,
    itbms_ya_reembolsado: Decimal,
) -> Reembolso:
    """RN-15. `pedido` es `detalle_venta_id -> unidades que se devuelven ahora`.

    Por línea se redondea el acumulado (lo ya devuelto más lo de ahora) y se resta lo ya
    reembolsado; el ITBMS se redondea sobre la base acumulada de TODA la venta y se resta lo ya
    reembolsado. Así las devoluciones sucesivas suman exactamente el total de la venta, sin
    centavos de diferencia, y devolver todo reembolsa justo lo que se pagó.
    """
    base_acumulada_venta = Decimal(0)
    base_por_linea: dict[int, Decimal] = {}
    for linea in lineas:
        ahora = pedido.get(linea.detalle_venta_id, 0)
        acumulado = base_acumulada(linea.importe_neto, linea.ya_devuelta + ahora, linea.vendida)
        base_acumulada_venta += acumulado
        if ahora:
            base_por_linea[linea.detalle_venta_id] = acumulado - linea.base_ya_reembolsada
    monto_base = sum(base_por_linea.values(), Decimal(0))
    itbms_acumulado = redondear(base_acumulada_venta * itbms_pct / _CIEN)
    monto_itbms = itbms_acumulado - itbms_ya_reembolsado
    return Reembolso(monto_base, monto_itbms, monto_base + monto_itbms, base_por_linea)


# ---------- Consulta ----------


def _consulta():
    return select(Devolucion).options(joinedload(Devolucion.usuario))


def obtener_devolucion(sesion: Session, devolucion_id: int) -> Devolucion:
    devolucion = None
    if id_posible(devolucion_id):
        devolucion = sesion.scalars(
            _consulta()
            .where(Devolucion.id == devolucion_id)
            .options(
                joinedload(Devolucion.articulos)
                .joinedload(DetalleDevolucion.detalle_venta)
                .joinedload(DetalleVenta.variante)
            )
            .execution_options(populate_existing=True)
        ).first()
    if devolucion is None:
        raise no_encontrado("devolucion", devolucion_id)
    return devolucion


def listar_devoluciones(
    sesion: Session, *, venta_id: int | None, pagina: int, tamano: int
) -> tuple[list[Devolucion], int]:
    """Más recientes primero (`id` descendente). Con `venta_id`, solo las de esa venta."""
    condiciones = [] if venta_id is None else [Devolucion.venta_id == venta_id]
    total = sesion.scalar(select(func.count()).select_from(Devolucion).where(*condiciones))
    devoluciones = sesion.scalars(
        _consulta()
        .where(*condiciones)
        .order_by(Devolucion.id.desc())
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(devoluciones), total


# ---------- Registro ----------


def _error_articulos(problema: str) -> ErrorApi:
    return ErrorApi(
        422,
        "VALIDACION_FALLIDA",
        "Los datos enviados no son válidos.",
        [{"campo": "articulos", "problema": problema}],
    )


def _devuelto_antes(sesion: Session, venta_id: int) -> dict[int, tuple[int, Decimal]]:
    """Por línea de la venta: unidades y base ya reembolsadas por devoluciones anteriores."""
    filas = sesion.execute(
        select(
            DetalleDevolucion.detalle_venta_id,
            func.sum(DetalleDevolucion.cantidad),
            func.sum(DetalleDevolucion.monto_base),
        )
        .join(DetalleVenta, DetalleVenta.id == DetalleDevolucion.detalle_venta_id)
        .where(DetalleVenta.venta_id == venta_id)
        .group_by(DetalleDevolucion.detalle_venta_id)
    ).all()
    return {linea_id: (int(unidades), base) for linea_id, unidades, base in filas}


def registrar_devolucion(sesion: Session, usuario: Usuario, datos: DevolucionCrear) -> Devolucion:
    """Crea la devolución, su detalle y un movimiento `devolucion` por artículo, todo junto.

    Lo primero es bloquear la fila de la venta (`FOR UPDATE`): de ahí en adelante nadie más
    devuelve de esa venta hasta que esta transacción termine, así que lo ya devuelto que se lee
    después es el definitivo. Sin ese bloqueo, dos devoluciones simultáneas leerían el mismo
    "ya devuelto" y juntas devolverían más de lo vendido; el bloqueo es de toda la venta (no de
    cada línea) porque el ITBMS se acumula sobre la venta entera. Después las variantes se
    bloquean en orden de id por el servicio de inventario (RN-22). Cualquier error deshace la
    transacción completa: no queda devolución, detalle, movimiento ni cambio de stock.
    """
    try:
        venta = None
        if id_posible(datos.venta_id):
            venta = sesion.scalars(
                select(Venta)
                .where(Venta.id == datos.venta_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).first()
        if venta is None:
            raise no_encontrado("venta", datos.venta_id)

        lineas = {
            linea.id: linea
            for linea in sesion.scalars(
                select(DetalleVenta)
                .where(DetalleVenta.venta_id == venta.id)
                .order_by(DetalleVenta.id)
                .execution_options(populate_existing=True)
            )
        }
        ajenos = [a.detalle_venta_id for a in datos.articulos if a.detalle_venta_id not in lineas]
        if ajenos:
            raise _error_articulos("Un artículo no pertenece a la venta.")

        devuelto = _devuelto_antes(sesion, venta.id)
        pedido = {a.detalle_venta_id: a.cantidad for a in datos.articulos}
        excedidos = [
            {
                "detalle_venta_id": linea_id,
                "vendido": lineas[linea_id].cantidad,
                "ya_devuelto": devuelto.get(linea_id, (0, Decimal(0)))[0],
                "solicitado": pedido[linea_id],
            }
            for linea_id in sorted(pedido)
            if devuelto.get(linea_id, (0, Decimal(0)))[0] + pedido[linea_id]
            > lineas[linea_id].cantidad
        ]
        if excedidos:
            raise ErrorApi(
                409,
                "DEVOLUCION_EXCEDE_VENDIDO",
                "No se puede devolver más de lo vendido.",
                excedidos,
            )

        itbms_ya_reembolsado = sesion.scalar(
            select(func.coalesce(func.sum(Devolucion.monto_itbms), 0)).where(
                Devolucion.venta_id == venta.id
            )
        )
        reembolso = calcular_reembolso(
            [
                LineaVendida(
                    linea.id,
                    linea.cantidad,
                    linea.importe_neto,
                    devuelto.get(linea.id, (0, Decimal(0)))[0],
                    devuelto.get(linea.id, (0, Decimal(0)))[1],
                )
                for linea in lineas.values()
            ],
            pedido,
            venta.itbms_pct,
            itbms_ya_reembolsado,
        )

        devolucion = Devolucion(
            venta_id=venta.id,
            usuario_id=usuario.id,
            motivo=datos.motivo,
            monto_base=reembolso.monto_base,
            monto_itbms=reembolso.monto_itbms,
            monto_reembolso=reembolso.monto_reembolso,
            articulos=[
                DetalleDevolucion(
                    detalle_venta_id=a.detalle_venta_id,
                    cantidad=a.cantidad,
                    monto_base=reembolso.base_por_linea[a.detalle_venta_id],
                )
                for a in datos.articulos
            ],
        )
        sesion.add(devolucion)
        sesion.flush()  # da el id a la devolución, que es el origen de los movimientos

        motivo = f"Devolución #{devolucion.id}: {datos.motivo}"
        inventario.aplicar_movimientos(
            sesion,
            usuario.id,
            [
                inventario.Cambio(
                    lineas[a.detalle_venta_id].variante_id,
                    TipoMovimiento.DEVOLUCION,
                    a.cantidad,
                    motivo,
                    devolucion_id=devolucion.id,
                )
                for a in datos.articulos
            ],
        )
        sesion.commit()
    except BaseException:
        sesion.rollback()  # todo o nada, aunque quien llama siga usando la sesión
        raise
    return obtener_devolucion(sesion, devolucion.id)
