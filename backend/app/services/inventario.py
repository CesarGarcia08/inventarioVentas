"""Servicio de inventario (RN-07, RN-20 a RN-22): el único código que cambia `variantes.stock`.

`aplicar_movimientos` NO confirma la transacción: las compras (#6), ventas (#7) y devoluciones (#9)
lo llaman dentro de la suya y confirman ellas, para que el movimiento y su documento se guarden
juntos o no se guarde nada.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.errores import ErrorApi, no_encontrado
from app.models import MovimientoInventario, TipoMovimiento, Variante
from app.schemas.comun import ID_MAXIMO, sin_caracter_nulo
from app.schemas.inventario import MOTIVO_MAXIMO, AjusteCrear
from app.services import alertas
from app.services.comun import condiciones_de_dias, id_posible

_TIPO_DEL_AJUSTE = {
    "dano": TipoMovimiento.AJUSTE_DANO,
    "extravio": TipoMovimiento.AJUSTE_EXTRAVIO,
}

# RN-20: signo y documento de origen de cada tipo (`ajuste_conteo` admite los dos signos).
_SIGNO = {
    TipoMovimiento.INVENTARIO_INICIAL: 1,
    TipoMovimiento.ENTRADA_COMPRA: 1,
    TipoMovimiento.DEVOLUCION: 1,
    TipoMovimiento.VENTA: -1,
    TipoMovimiento.AJUSTE_DANO: -1,
    TipoMovimiento.AJUSTE_EXTRAVIO: -1,
}
_ORIGEN = {
    TipoMovimiento.VENTA: "venta_id",
    TipoMovimiento.ENTRADA_COMPRA: "compra_id",
    TipoMovimiento.DEVOLUCION: "devolucion_id",
}


@dataclass(frozen=True)
class Cambio:
    """Un movimiento por registrar. `cantidad` lleva signo: positiva suma y negativa resta."""

    variante_id: int
    tipo: TipoMovimiento
    cantidad: int
    motivo: str
    venta_id: int | None = None
    compra_id: int | None = None
    devolucion_id: int | None = None

    def __post_init__(self) -> None:
        # Un uso incorrecto es un error de programación: se detecta aquí, antes de tocar el stock.
        if self.cantidad == 0 or (self.tipo in _SIGNO and self.cantidad * _SIGNO[self.tipo] < 0):
            raise ValueError(f"Cantidad {self.cantidad} no válida para {self.tipo}.")
        origenes = {"venta_id", "compra_id", "devolucion_id"}
        recibidos = {nombre for nombre in origenes if getattr(self, nombre) is not None}
        if recibidos != ({_ORIGEN[self.tipo]} if self.tipo in _ORIGEN else set()):
            raise ValueError(f"Origen no válido para {self.tipo}.")


def _error_validacion(campo: str, problema: str) -> ErrorApi:
    return ErrorApi(
        422,
        "VALIDACION_FALLIDA",
        "Los datos enviados no son válidos.",
        [{"campo": campo, "problema": problema}],
    )


def _motivo_limpio(motivo: str) -> str:
    """Sin espacios laterales, no vacío, de hasta 200 caracteres y sin caracteres que PostgreSQL
    no acepta (RN-20). Se revisa aquí y no solo en la API: compras, ventas y devoluciones
    llaman a este servicio sin pasar por el esquema de ajustes."""
    try:
        motivo = sin_caracter_nulo(motivo).strip()
    except ValueError as error:
        raise _error_validacion("motivo", str(error)) from None
    if not motivo:
        raise _error_validacion("motivo", "El motivo no puede estar vacío.")
    if len(motivo) > MOTIVO_MAXIMO:
        raise _error_validacion(
            "motivo", f"El motivo no puede pasar de {MOTIVO_MAXIMO} caracteres."
        )
    return motivo


def _cargar_variantes(sesion: Session, ids: Sequence[int], bloquear: bool) -> dict[int, Variante]:
    ids = sorted(set(ids))
    consulta = (
        select(Variante)
        .where(Variante.id.in_([i for i in ids if id_posible(i)]))
        .order_by(Variante.id)
        .execution_options(populate_existing=True)
    )
    variantes = sesion.scalars(consulta.with_for_update() if bloquear else consulta).all()
    por_id = {variante.id: variante for variante in variantes}
    for variante_id in ids:
        if variante_id not in por_id:
            raise no_encontrado("variante", variante_id)
    return por_id


def bloquear_variantes(sesion: Session, ids: Sequence[int]) -> dict[int, Variante]:
    """Bloquea las variantes (`FOR UPDATE`, en orden de id: así dos operaciones no se cruzan).

    `populate_existing` obliga a releer el stock aunque la sesión ya tuviera la variante en
    memoria; sin eso se calcularía con un valor viejo. Una variante que no existe da 404.
    """
    return _cargar_variantes(sesion, ids, bloquear=True)


def leer_variantes(sesion: Session, ids: Sequence[int]) -> dict[int, Variante]:
    """Como `bloquear_variantes` pero sin bloquear: para consultas que no cambian nada
    (`POST /api/ventas/calcular`). El stock leído es solo una vista previa."""
    return _cargar_variantes(sesion, ids, bloquear=False)


def faltante(variante: Variante, solicitado: int) -> dict:
    """Un elemento del `detalle` de `STOCK_INSUFICIENTE` (api.md, sección 1)."""
    return {
        "variante_id": variante.id,
        "sku": variante.sku,
        "solicitado": solicitado,
        "disponible": variante.stock,
    }


def aplicar_movimientos(
    sesion: Session, usuario_id: int, cambios: Sequence[Cambio]
) -> list[MovimientoInventario]:
    """Registra todos los movimientos y actualiza el stock, o no hace nada (todo o nada).

    Bloquea las variantes, valida todas y recién entonces cambia algo. No repite variantes en una
    misma llamada (422): compras y ventas ya exigen artículos distintos (RN-10, RN-11).
    Sin stock suficiente: 409 `STOCK_INSUFICIENTE` con TODOS los artículos faltantes en `detalle`.
    Devuelve los movimientos en el mismo orden que `cambios`. No confirma la transacción.
    """
    if not cambios:
        raise _error_validacion("articulos", "Se necesita al menos un movimiento.")
    ids = [cambio.variante_id for cambio in cambios]
    if len(set(ids)) != len(ids):
        raise _error_validacion("variante_id", "La variante está repetida.")
    motivos = [_motivo_limpio(cambio.motivo) for cambio in cambios]

    variantes = bloquear_variantes(sesion, ids)  # desde aquí el stock leído es el definitivo

    faltantes = []
    for cambio in sorted(cambios, key=lambda c: c.variante_id):
        variante = variantes[cambio.variante_id]
        nuevo = variante.stock + cambio.cantidad
        if nuevo < 0:
            faltantes.append(faltante(variante, -cambio.cantidad))
        elif nuevo > ID_MAXIMO:
            raise _error_validacion("cantidad", "El stock resultante supera el máximo permitido.")
    if faltantes:
        raise ErrorApi(409, "STOCK_INSUFICIENTE", "No hay stock suficiente.", faltantes)

    movimientos = []
    for cambio, motivo in zip(cambios, motivos, strict=True):
        variante = variantes[cambio.variante_id]
        variante.stock += cambio.cantidad
        movimientos.append(
            MovimientoInventario(
                variante=variante,
                usuario_id=usuario_id,
                tipo=cambio.tipo.value,
                cantidad=cambio.cantidad,
                stock_resultante=variante.stock,
                motivo=motivo,
                venta_id=cambio.venta_id,
                compra_id=cambio.compra_id,
                devolucion_id=cambio.devolucion_id,
            )
        )
    sesion.add_all(movimientos)
    sesion.flush()
    # RN-23: con las variantes bloqueadas y el stock final, en esta misma transacción.
    alertas.evaluar(sesion, [variantes[c.variante_id] for c in cambios])
    return movimientos


def ajustar_inventario(
    sesion: Session, usuario_id: int, datos: AjusteCrear
) -> MovimientoInventario:
    """Ajuste del administrador por daño, extravío o conteo físico (RN-21). No confirma."""
    if datos.tipo == "conteo":
        # La diferencia se calcula con el stock ya bloqueado, no con uno leído antes.
        variante = bloquear_variantes(sesion, [datos.variante_id])[datos.variante_id]
        diferencia = datos.stock_contado - variante.stock
        if diferencia == 0:
            raise ErrorApi(422, "SIN_DIFERENCIA", "El conteo coincide con el stock del sistema.")
        tipo = TipoMovimiento.AJUSTE_CONTEO
    else:
        diferencia = -datos.cantidad
        tipo = _TIPO_DEL_AJUSTE[datos.tipo]
    cambio = Cambio(datos.variante_id, tipo, diferencia, datos.motivo)
    return aplicar_movimientos(sesion, usuario_id, [cambio])[0]


def listar_movimientos(
    sesion: Session,
    *,
    variante_id: int | None,
    tipo: TipoMovimiento | None,
    usuario_id: int | None,
    desde: date | None,
    hasta: date | None,
    pagina: int,
    tamano: int,
) -> tuple[list[MovimientoInventario], int]:
    """Más recientes primero (`id` descendente). `desde` y `hasta`: días de Panamá, inclusivos."""
    condiciones = condiciones_de_dias(MovimientoInventario.fecha, desde, hasta)
    if variante_id is not None:
        condiciones.append(MovimientoInventario.variante_id == variante_id)
    if tipo is not None:
        condiciones.append(MovimientoInventario.tipo == tipo.value)
    if usuario_id is not None:
        condiciones.append(MovimientoInventario.usuario_id == usuario_id)

    total = sesion.scalar(
        select(func.count()).select_from(MovimientoInventario).where(*condiciones)
    )
    movimientos = sesion.scalars(
        select(MovimientoInventario)
        .where(*condiciones)
        .options(
            joinedload(MovimientoInventario.variante), joinedload(MovimientoInventario.usuario)
        )
        .order_by(MovimientoInventario.id.desc())
        .offset((pagina - 1) * tamano)
        .limit(tamano)
    ).all()
    return list(movimientos), total
