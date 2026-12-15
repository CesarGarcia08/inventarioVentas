"""Ventas (RN-11 a RN-14, RN-20, RN-22): registran un documento y descuentan stock, o nada.

El cálculo (RN-12) vive en funciones puras sobre `Decimal`, sin base de datos, y lo comparten
`POST /api/ventas/calcular` y `POST /api/ventas`: así los dos devuelven siempre lo mismo.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app import reloj
from app.config import get_settings
from app.errores import ErrorApi, no_encontrado
from app.models import (
    DetalleVenta,
    Producto,
    Promocion,
    TipoMovimiento,
    Usuario,
    Variante,
    Venta,
)
from app.schemas.ventas import VentaCrear
from app.services import inventario, promociones
from app.services.comun import condiciones_de_dias, id_posible

# Lo más grande que cabe en `NUMERIC(12,2)`.
TOTAL_MAXIMO = Decimal("9999999999.99")
_CENTAVO = Decimal("0.01")
_CIEN = Decimal(100)


def redondear(valor: Decimal) -> Decimal:
    """Redondeo comercial a 2 decimales, *half up*: 0.005 pasa a 0.01 (RN-12)."""
    return valor.quantize(_CENTAVO, rounding=ROUND_HALF_UP)


# ---------- Cálculo (RN-12): funciones puras ----------


@dataclass(frozen=True)
class Importes:
    """Pasos 1 a 5 de RN-12 para un artículo."""

    importe_bruto: Decimal
    descuento_monto: Decimal
    importe_neto: Decimal
    descuento_limitado: bool


@dataclass(frozen=True)
class Totales:
    """Pasos 6 a 10 de RN-12 para la venta."""

    subtotal: Decimal
    descuento_total: Decimal
    base_imponible: Decimal
    itbms: Decimal
    total: Decimal


def calcular_importes(
    precio_unitario: Decimal, costo_unitario: Decimal, cantidad: int, descuento_pct: Decimal
) -> Importes:
    """RN-12, pasos 1 a 5, con el piso de costo de RN-19.

    El bruto es exacto; el descuento calculado se redondea una vez; el descuento real no puede
    dejar el neto por debajo de `costo × cantidad` (si lo hiciera, se limita y se avisa).
    """
    bruto = precio_unitario * cantidad
    calculado = redondear(bruto * descuento_pct / _CIEN)
    maximo = max(bruto - costo_unitario * cantidad, Decimal(0))
    descuento = min(calculado, maximo)
    return Importes(bruto, descuento, bruto - descuento, descuento_limitado=calculado > maximo)


def calcular_totales(importes: Sequence[Importes], itbms_pct: Decimal) -> Totales:
    """RN-12, pasos 6 a 10. El ITBMS se redondea una sola vez, sobre la base de toda la venta."""
    subtotal = sum((i.importe_bruto for i in importes), Decimal(0))
    descuento_total = sum((i.descuento_monto for i in importes), Decimal(0))
    base = subtotal - descuento_total
    itbms = redondear(base * itbms_pct / _CIEN)
    return Totales(subtotal, descuento_total, base, itbms, base + itbms)


def tasa_itbms() -> Decimal:
    """Tasa vigente (RN-12: 7.00 por defecto, configurable con `ITBMS_PCT`)."""
    return get_settings().itbms_pct


# ---------- Promociones (RN-17, RN-18) ----------


@dataclass(frozen=True)
class PromocionAplicada:
    id: int
    nombre: str
    descuento_pct: Decimal


def buscar_promocion(vigentes: Sequence[Promocion], categoria_id: int) -> PromocionAplicada | None:
    """Paso 2 de RN-12: la mejor promoción vigente para un producto de esa categoría, o `None`.

    `vigentes` ya viene filtrada por fecha y `activa`: se carga una sola vez por venta.
    """
    mejor = promociones.mejor_promocion(vigentes, categoria_id)
    if mejor is None:
        return None
    return PromocionAplicada(mejor.id, mejor.nombre, mejor.descuento_pct)


# ---------- Venta calculada (todavía sin guardar) ----------


@dataclass
class ArticuloCalculado:
    variante_id: int
    sku: str
    producto: str
    talla: str
    color: str
    cantidad: int
    precio_unitario: Decimal
    costo_unitario: Decimal
    promocion: PromocionAplicada | None
    descuento_pct: Decimal
    descuento_monto: Decimal
    descuento_limitado: bool
    importe_bruto: Decimal
    importe_neto: Decimal
    cantidad_devuelta: int = 0  # una venta que aún no se guarda no tiene devoluciones


@dataclass
class VentaCalculada:
    usuario: Usuario
    notas: str | None
    itbms_pct: Decimal
    subtotal: Decimal
    descuento_total: Decimal
    base_imponible: Decimal
    itbms: Decimal
    total: Decimal
    articulos: list[ArticuloCalculado] = field(default_factory=list)


def _validacion(campo: str, problema: str) -> ErrorApi:
    return ErrorApi(
        422,
        "VALIDACION_FALLIDA",
        "Los datos enviados no son válidos.",
        [{"campo": campo, "problema": problema}],
    )


def _calcular(
    sesion: Session, usuario: Usuario, datos: VentaCrear, *, bloquear: bool
) -> VentaCalculada:
    """Valida y calcula la venta con los precios y costos actuales del catálogo (RN-13).

    Orden de los errores: variante inexistente (404), producto inactivo (409), stock (409) y,
    por último, un importe que no cabe en la base (422). Con `bloquear` las variantes quedan
    bloqueadas (`FOR UPDATE`) hasta que quien llama confirme o deshaga; sin él solo se leen.
    """
    ids = [a.variante_id for a in datos.articulos]
    cargar = inventario.bloquear_variantes if bloquear else inventario.leer_variantes
    variantes = cargar(sesion, ids)
    # Los productos se releen aquí: el precio y el costo que se congelan son los de este momento.
    productos = {
        p.id: p
        for p in sesion.scalars(
            select(Producto)
            .where(Producto.id.in_({v.producto_id for v in variantes.values()}))
            .execution_options(populate_existing=True)
        )
    }

    inactivos = [
        {"variante_id": v.id, "sku": v.sku, "producto": productos[v.producto_id].nombre}
        for v in sorted(variantes.values(), key=lambda v: v.id)
        if not productos[v.producto_id].activo
    ]
    if inactivos:
        raise ErrorApi(409, "PRODUCTO_INACTIVO", "Hay productos inactivos en la venta.", inactivos)

    pedido = {a.variante_id: a.cantidad for a in datos.articulos}
    faltantes = [
        inventario.faltante(variantes[i], pedido[i])
        for i in sorted(pedido)
        if variantes[i].stock < pedido[i]
    ]
    if faltantes:
        raise ErrorApi(409, "STOCK_INSUFICIENTE", "No hay stock suficiente.", faltantes)

    # "Hoy" se lee una sola vez y las promociones vigentes se cargan una sola vez: toda la venta
    # usa el mismo día y las mismas promociones, aunque el reloj o el administrador cambien.
    vigentes = promociones.promociones_vigentes(sesion, reloj.hoy())

    articulos = []
    importes = []
    for pedido_articulo in datos.articulos:
        variante = variantes[pedido_articulo.variante_id]
        producto = productos[variante.producto_id]
        promocion = buscar_promocion(vigentes, producto.categoria_id)
        pct = promocion.descuento_pct if promocion else Decimal("0.00")
        calculo = calcular_importes(
            producto.precio_venta, producto.precio_costo, pedido_articulo.cantidad, pct
        )
        importes.append(calculo)
        articulos.append(
            ArticuloCalculado(
                variante_id=variante.id,
                sku=variante.sku,
                producto=producto.nombre,
                talla=variante.talla,
                color=variante.color,
                cantidad=pedido_articulo.cantidad,
                precio_unitario=producto.precio_venta,
                costo_unitario=producto.precio_costo,
                promocion=promocion,
                descuento_pct=pct,
                descuento_monto=calculo.descuento_monto,
                descuento_limitado=calculo.descuento_limitado,
                importe_bruto=calculo.importe_bruto,
                importe_neto=calculo.importe_neto,
            )
        )

    itbms_pct = tasa_itbms()
    totales = calcular_totales(importes, itbms_pct)
    if max(totales.subtotal, totales.total) > TOTAL_MAXIMO:
        raise _validacion("articulos", "El total de la venta supera el máximo permitido.")
    return VentaCalculada(
        usuario=usuario,
        notas=datos.notas,
        itbms_pct=itbms_pct,
        subtotal=totales.subtotal,
        descuento_total=totales.descuento_total,
        base_imponible=totales.base_imponible,
        itbms=totales.itbms,
        total=totales.total,
        articulos=articulos,
    )


def calcular_venta(sesion: Session, usuario: Usuario, datos: VentaCrear) -> VentaCalculada:
    """`POST /api/ventas/calcular`: lo mismo que registrar, sin guardar, bloquear ni descontar."""
    return _calcular(sesion, usuario, datos, bloquear=False)


# ---------- Registro y consulta ----------


def _consulta():
    return select(Venta).options(joinedload(Venta.usuario))


def obtener_venta(sesion: Session, venta_id: int) -> Venta:
    venta = None
    if id_posible(venta_id):
        venta = sesion.scalars(
            _consulta()
            .where(Venta.id == venta_id)
            .options(
                joinedload(Venta.articulos)
                .joinedload(DetalleVenta.variante)
                .joinedload(Variante.producto)
            )
            .execution_options(populate_existing=True)
        ).first()
    if venta is None:
        raise no_encontrado("venta", venta_id)
    return venta


def registrar_venta(sesion: Session, usuario: Usuario, datos: VentaCrear) -> Venta:
    """Crea la venta, su detalle y un movimiento `venta` por artículo, todo junto (RN-11).

    Bloquea las variantes (en orden de id) antes de leer el stock: dos ventas de la última unidad
    se turnan y la segunda recibe 409 `STOCK_INSUFICIENTE` (RN-22). Cualquier error deshace la
    transacción completa: no queda venta, detalle, movimiento ni cambio de stock.
    """
    try:
        calculo = _calcular(sesion, usuario, datos, bloquear=True)
        venta = Venta(
            usuario_id=usuario.id,
            notas=calculo.notas,
            itbms_pct=calculo.itbms_pct,
            subtotal=calculo.subtotal,
            descuento_total=calculo.descuento_total,
            base_imponible=calculo.base_imponible,
            itbms=calculo.itbms,
            total=calculo.total,
            articulos=[
                DetalleVenta(
                    variante_id=a.variante_id,
                    cantidad=a.cantidad,
                    precio_unitario=a.precio_unitario,
                    costo_unitario=a.costo_unitario,
                    promocion_id=a.promocion.id if a.promocion else None,
                    promocion_nombre=a.promocion.nombre if a.promocion else None,
                    descuento_pct=a.descuento_pct,
                    descuento_monto=a.descuento_monto,
                    descuento_limitado=a.descuento_limitado,
                    importe_bruto=a.importe_bruto,
                    importe_neto=a.importe_neto,
                )
                for a in calculo.articulos
            ],
        )
        sesion.add(venta)
        sesion.flush()  # da el id a la venta, que es el origen de los movimientos

        motivo = f"Venta #{venta.id}"
        inventario.aplicar_movimientos(
            sesion,
            usuario.id,
            [
                inventario.Cambio(
                    a.variante_id,
                    TipoMovimiento.VENTA,
                    -a.cantidad,
                    motivo,
                    venta_id=venta.id,
                )
                for a in calculo.articulos
            ],
        )
        sesion.commit()
    except BaseException:
        sesion.rollback()  # todo o nada, aunque quien llama siga usando la sesión
        raise
    return obtener_venta(sesion, venta.id)


def listar_ventas(
    sesion: Session,
    *,
    desde: date | None,
    hasta: date | None,
    usuario_id: int | None,
    pagina: int,
    tamano: int,
) -> tuple[list[Venta], int]:
    """Más recientes primero (`id` descendente). `desde` y `hasta`: días de Panamá, inclusivos."""
    condiciones = condiciones_de_dias(Venta.fecha, desde, hasta)
    if usuario_id is not None:
        condiciones.append(Venta.usuario_id == usuario_id)
    total = sesion.scalar(select(func.count()).select_from(Venta).where(*condiciones))
    ventas = sesion.scalars(
        _consulta()
        .where(*condiciones)
        .order_by(Venta.id.desc())
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(ventas), total
