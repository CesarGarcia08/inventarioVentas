"""Reportes de ventas e inventario (RN-24). Solo lectura.

Cada reporte sale de **una sola sentencia SQL**: PostgreSQL la ejecuta con una única vista de los
datos, así que ventas, devoluciones y totales de una respuesta nunca mezclan dos momentos. Las
sumas las hace la base (no se cargan ventas en memoria) y el dinero siempre es `Decimal`.

Los servicios devuelven objetos simples (`dataclass`) para que las herramientas MCP del issue #12
puedan usar las mismas funciones.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from sqlalchemy import Date, cast, collate, func, literal, literal_column, select
from sqlalchemy.orm import Session

from app.errores import ErrorApi, no_encontrado
from app.models import (
    Categoria,
    DetalleDevolucion,
    DetalleVenta,
    Devolucion,
    Producto,
    Variante,
    Venta,
)
from app.services.comun import condiciones_de_dias, id_posible

DIAS_MAXIMOS = 366  # tope del rango de `ventas-por-dia`: una fila por día, con ceros incluidos
LIMITE_DEFECTO = 10
LIMITE_MAXIMO = 100

_CERO = Decimal("0.00")


def _error_validacion(campo: str, problema: str) -> ErrorApi:
    return ErrorApi(
        422,
        "VALIDACION_FALLIDA",
        "Los datos enviados no son válidos.",
        [{"campo": campo, "problema": problema}],
    )


# ---------- Ventas por día ----------


@dataclass(frozen=True)
class DiaVentas:
    fecha: date
    num_ventas: int
    ventas_total: Decimal
    devoluciones_total: Decimal
    neto: Decimal


@dataclass(frozen=True)
class TotalesVentas:
    num_ventas: int
    ventas_total: Decimal
    devoluciones_total: Decimal
    neto: Decimal


@dataclass(frozen=True)
class VentasPorDia:
    desde: date
    hasta: date
    dias: list[DiaVentas]
    totales: TotalesVentas


def _dia_de_panama(columna):
    """El día de Panamá (UTC-5 fijo, igual que `ZONA_PANAMA`) de una marca de tiempo."""
    en_utc = func.timezone(literal_column("'UTC'"), columna)
    return cast(en_utc - literal_column("interval '5 hours'"), Date)


def ventas_por_dia(sesion: Session, desde: date, hasta: date) -> VentasPorDia:
    """`desde` y `hasta` inclusivos, días de `America/Panama` (RN-24).

    Cada devolución cuenta en el día en que se hizo, no en el de la venta que devuelve. Los días
    sin movimiento salen con ceros. Orden de errores: `desde > hasta` y luego más de
    `DIAS_MAXIMOS` días, ambos 422 (campo `hasta`).
    """
    filtro_ventas = condiciones_de_dias(Venta.fecha, desde, hasta)  # 422 si desde > hasta
    filtro_devoluciones = condiciones_de_dias(Devolucion.fecha, desde, hasta)
    cantidad_de_dias = (hasta - desde).days + 1
    if cantidad_de_dias > DIAS_MAXIMOS:
        raise _error_validacion("hasta", f"El rango no puede pasar de {DIAS_MAXIMOS} días.")

    dia_venta = _dia_de_panama(Venta.fecha)
    dia_devolucion = _dia_de_panama(Devolucion.fecha)
    ventas = (
        select(
            dia_venta.label("dia"),
            func.count().label("num_ventas"),
            func.sum(Venta.total).label("ventas_total"),
            literal(0).label("devoluciones_total"),
        )
        .where(*filtro_ventas)
        .group_by(dia_venta)
    )
    devoluciones = (
        select(
            dia_devolucion.label("dia"),
            literal(0).label("num_ventas"),
            literal(0).label("ventas_total"),
            func.sum(Devolucion.monto_reembolso).label("devoluciones_total"),
        )
        .where(*filtro_devoluciones)
        .group_by(dia_devolucion)
    )
    filas = sesion.execute(ventas.union_all(devoluciones)).all()

    por_dia: dict[date, list] = {}
    for dia, num, vendido, devuelto in filas:
        acumulado = por_dia.setdefault(dia, [0, Decimal(0), Decimal(0)])
        acumulado[0] += num
        acumulado[1] += Decimal(vendido)
        acumulado[2] += Decimal(devuelto)

    dias = []
    for n in range(cantidad_de_dias):
        fecha = desde + timedelta(days=n)
        num, vendido, devuelto = por_dia.get(fecha, (0, _CERO, _CERO))
        dias.append(DiaVentas(fecha, num, vendido, devuelto, vendido - devuelto))
    vendido_total = sum((d.ventas_total for d in dias), _CERO)
    devuelto_total = sum((d.devoluciones_total for d in dias), _CERO)
    totales = TotalesVentas(
        sum(d.num_ventas for d in dias),
        vendido_total,
        devuelto_total,
        vendido_total - devuelto_total,
    )
    return VentasPorDia(desde, hasta, dias, totales)


# ---------- Más vendidos ----------


@dataclass(frozen=True)
class ItemMasVendido:
    clave: str
    unidades: int
    producto_id: int | None = None  # solo al agrupar por producto


@dataclass(frozen=True)
class MasVendidos:
    agrupar_por: Literal["producto", "talla"]
    desde: date
    hasta: date
    categoria: Categoria | None
    items: list[ItemMasVendido]


def mas_vendidos(
    sesion: Session,
    desde: date,
    hasta: date,
    agrupar_por: Literal["producto", "talla"] = "producto",
    categoria_id: int | None = None,
    limite: int = LIMITE_DEFECTO,
) -> MasVendidos:
    """Unidades netas = vendidas en el período menos devueltas en el período (RN-24).

    Una devolución cuenta en el período de su propia fecha, aunque la venta sea anterior. Solo
    entran los grupos con unidades netas mayores que 0. Orden: unidades de mayor a menor y, en un
    empate, producto por `id` ascendente o talla en orden alfabético byte a byte (`"C"`).
    Por talla, "M" y "m" son la misma talla (la clave es la menor de las escrituras).
    """
    filtro_ventas = condiciones_de_dias(Venta.fecha, desde, hasta)  # 422 si desde > hasta
    filtro_devoluciones = condiciones_de_dias(Devolucion.fecha, desde, hasta)
    if not 1 <= limite <= LIMITE_MAXIMO:
        raise _error_validacion("limite", "Valor fuera del rango permitido.")
    categoria = None
    if categoria_id is not None:
        categoria = sesion.get(Categoria, categoria_id) if id_posible(categoria_id) else None
        if categoria is None:
            raise no_encontrado("categoria", categoria_id)

    # Cada lado se suma por variante antes de unirlos: así la base no maneja una fila por línea.
    vendidas = (
        select(
            DetalleVenta.variante_id.label("variante_id"),
            func.sum(DetalleVenta.cantidad).label("u"),
        )
        .join(Venta, Venta.id == DetalleVenta.venta_id)
        .where(*filtro_ventas)
        .group_by(DetalleVenta.variante_id)
    )
    devueltas = (
        select(
            DetalleVenta.variante_id.label("variante_id"),
            -func.sum(DetalleDevolucion.cantidad).label("u"),
        )
        .select_from(DetalleDevolucion)
        .join(Devolucion, Devolucion.id == DetalleDevolucion.devolucion_id)
        .join(DetalleVenta, DetalleVenta.id == DetalleDevolucion.detalle_venta_id)
        .where(*filtro_devoluciones)
        .group_by(DetalleVenta.variante_id)
    )
    movimientos = vendidas.union_all(devueltas).subquery("netas")
    unidades = func.sum(movimientos.c.u)

    consulta = (
        select(unidades.label("unidades"))
        .select_from(movimientos)
        .join(Variante, Variante.id == movimientos.c.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
    )
    if categoria_id is not None:
        consulta = consulta.where(Producto.categoria_id == categoria_id)
    if agrupar_por == "producto":
        consulta = (
            consulta.add_columns(Producto.nombre, Producto.id)
            .group_by(Producto.id, Producto.nombre)
            .order_by(unidades.desc(), Producto.id)
        )
    else:
        clave = func.min(collate(Variante.talla, "C"))
        consulta = (
            consulta.add_columns(clave)
            .group_by(func.lower(Variante.talla))
            .order_by(unidades.desc(), clave)
        )
    filas = sesion.execute(consulta.having(unidades > 0).limit(limite)).all()

    if agrupar_por == "producto":
        items = [ItemMasVendido(nombre, int(u), producto_id) for u, nombre, producto_id in filas]
    else:
        items = [ItemMasVendido(talla, int(u)) for u, talla in filas]
    return MasVendidos(agrupar_por, desde, hasta, categoria, items)


# ---------- Ganancia ----------


@dataclass(frozen=True)
class GananciaProducto:
    producto_id: int
    producto: str
    unidades: int
    ingresos: Decimal
    costo: Decimal
    ganancia: Decimal


@dataclass(frozen=True)
class TotalesGanancia:
    ingresos: Decimal
    costo: Decimal
    ganancia: Decimal


@dataclass(frozen=True)
class Ganancia:
    desde: date
    hasta: date
    totales: TotalesGanancia
    productos: list[GananciaProducto]


def ganancia(sesion: Session, desde: date, hasta: date, limite: int = LIMITE_DEFECTO) -> Ganancia:
    """Ganancia del período, por producto y en total (RN-24).

    `ingresos` = Σ `importe_neto` de las ventas del período (sin ITBMS, con descuentos) menos
    Σ `monto_base` de las devoluciones del período. `costo` = Σ `costo_unitario` congelado en la
    venta × cantidad vendida, menos el mismo costo congelado de la línea × cantidad devuelta.
    Nunca se usa `producto.precio_costo`: cambiarlo no altera ganancias pasadas.

    Cada devolución cuenta el día en que se hizo, así que las cifras de un producto pueden ser
    negativas. Aparece todo producto con movimiento en el período (también con ganancia cero o
    negativa). Orden: ganancia de mayor a menor y `producto_id` ascendente. `totales` suma TODOS
    los productos, no solo los `limite` mostrados. No hay tope de días: la respuesta no crece con
    el rango (igual que `mas_vendidos`).
    """
    filtro_ventas = condiciones_de_dias(Venta.fecha, desde, hasta)  # 422 si desde > hasta
    filtro_devoluciones = condiciones_de_dias(Devolucion.fecha, desde, hasta)
    if not 1 <= limite <= LIMITE_MAXIMO:
        raise _error_validacion("limite", "Valor fuera del rango permitido.")

    vendidas = (
        select(
            DetalleVenta.variante_id.label("variante_id"),
            func.sum(DetalleVenta.cantidad).label("u"),
            func.sum(DetalleVenta.importe_neto).label("ingresos"),
            func.sum(DetalleVenta.costo_unitario * DetalleVenta.cantidad).label("costo"),
        )
        .join(Venta, Venta.id == DetalleVenta.venta_id)
        .where(*filtro_ventas)
        .group_by(DetalleVenta.variante_id)
    )
    devueltas = (
        select(
            DetalleVenta.variante_id.label("variante_id"),
            -func.sum(DetalleDevolucion.cantidad).label("u"),
            -func.sum(DetalleDevolucion.monto_base).label("ingresos"),
            -func.sum(DetalleVenta.costo_unitario * DetalleDevolucion.cantidad).label("costo"),
        )
        .select_from(DetalleDevolucion)
        .join(Devolucion, Devolucion.id == DetalleDevolucion.devolucion_id)
        .join(DetalleVenta, DetalleVenta.id == DetalleDevolucion.detalle_venta_id)
        .where(*filtro_devoluciones)
        .group_by(DetalleVenta.variante_id)
    )
    movimientos = vendidas.union_all(devueltas).subquery("movimientos")
    unidades = func.sum(movimientos.c.u)
    ingresos = func.sum(movimientos.c.ingresos)
    costo = func.sum(movimientos.c.costo)
    utilidad = ingresos - costo

    # Los totales son ventanas sobre los productos ya agrupados: se calculan antes del LIMIT.
    consulta = (
        select(
            Producto.id,
            Producto.nombre,
            unidades,
            ingresos,
            costo,
            utilidad,
            func.sum(ingresos).over(),
            func.sum(costo).over(),
        )
        .select_from(movimientos)
        .join(Variante, Variante.id == movimientos.c.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .group_by(Producto.id, Producto.nombre)
        .order_by(utilidad.desc(), Producto.id)
        .limit(limite)
    )
    filas = sesion.execute(consulta).all()

    productos = [
        GananciaProducto(pid, nombre, int(u), Decimal(i), Decimal(c), Decimal(g))
        for pid, nombre, u, i, c, g, _, _ in filas
    ]
    if filas:
        total_ingresos, total_costo = Decimal(filas[0][6]), Decimal(filas[0][7])
    else:
        total_ingresos = total_costo = _CERO
    totales = TotalesGanancia(total_ingresos, total_costo, total_ingresos - total_costo)
    return Ganancia(desde, hasta, totales, productos)


# ---------- Valor del inventario ----------


@dataclass(frozen=True)
class ValorInventario:
    valor_costo: Decimal
    valor_venta: Decimal
    unidades: int
    variantes: int


def valor_inventario(sesion: Session) -> ValorInventario:
    """`Σ stock × precio` actual del catálogo, de todas las variantes, activas o no (RN-24)."""
    fila = sesion.execute(
        select(
            func.coalesce(func.sum(Variante.stock * Producto.precio_costo), 0),
            func.coalesce(func.sum(Variante.stock * Producto.precio_venta), 0),
            func.coalesce(func.sum(Variante.stock), 0),
            func.count(),
        ).join(Producto, Producto.id == Variante.producto_id)
    ).one()
    costo, venta, unidades, variantes = fila
    return ValorInventario(Decimal(costo), Decimal(venta), int(unidades), variantes)
