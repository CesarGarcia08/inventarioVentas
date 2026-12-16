"""Prepara los datos de demostración de Percha en la base `percha_demo` (issue #17).

Uso, desde backend/:
    uv run python -m app.preparar_demo

Qué hace, en este orden:
1. Toma `DATABASE_URL` de la configuración y cambia SOLO el nombre de la base a `percha_demo`.
2. Se niega a seguir si la base real (`SELECT current_database()`) no termina en `_demo`: el comando
   borra y recrea los datos, así que nunca toca `percha`. Si la base no existe, explica cómo crearla
   en pgAdmin (el usuario de la aplicación no tiene CREATEDB) y sale con código distinto de 0.
3. Pide por teclado las contraseñas del administrador y del vendedor (no existen por defecto).
4. Aplica las migraciones hasta `head`, vacía todas las tablas y crea los datos con los servicios
   reales (`app/services/`), dentro de UNA transacción: si algo falla no queda nada a medias.
5. Imprime un resumen (sin URLs, claves ni secretos).

Los servicios fechan todo con la hora de ahora; el comando repone después, por SQL y solo en la base
demo, la fecha de cada documento y de sus movimientos para repartir la historia en los últimos 45
días respecto de HOY en America/Panama. Con la semilla fija, el mismo día da siempre el mismo
resultado. Preparar la demostración NUNCA envía un webhook ni un correo (ver `_sin_envios`).
"""

import argparse
import getpass
import random
import re
import sys
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, create_engine, make_url, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app import reloj
from app.models import Rol
from app.schemas.catalogo import ProductoCrear, VarianteCrear
from app.schemas.compras import CompraCrear, ProveedorCrear
from app.schemas.comun import ZONA_PANAMA
from app.schemas.devoluciones import DevolucionCrear
from app.schemas.inventario import AjusteCrear
from app.schemas.promociones import PromocionCrear
from app.schemas.ventas import VentaCrear
from app.services import (
    alertas,
    categorias,
    compras,
    devoluciones,
    inventario,
    productos,
    proveedores,
    variantes,
    ventas,
)
from app.services import promociones as servicio_promociones
from app.services.usuarios import LARGO_MAXIMO_PASSWORD, LARGO_MINIMO_PASSWORD, crear_usuario

# ---------- Constantes documentadas (README, sección "Preparar la demostración") ----------

NOMBRE_BASE_DEMO = "percha_demo"
SUFIJO_DEMO = "_demo"
# Bases que nunca se tocan, aunque el sufijo permitido las dejara pasar (`percha_e2e_test`).
BASES_PROHIBIDAS = frozenset({"percha", "percha_e2e_test"})

EMAIL_ADMIN = "admin@percha.test"
EMAIL_VENDEDOR = "vendedor@percha.test"
NOMBRE_ADMIN = "Carmen Rodríguez"
NOMBRE_VENDEDOR = "Luis Batista"

# La prenda de la demostración: queda a UNA unidad de su stock mínimo y sin alerta abierta, así
# que en vivo una venta de 1 unidad dispara la alerta (y el correo, si n8n está encendido).
SKU_DEMO = "JEAN-32"
MINIMO_DEMO = 5

ROL_MCP = "mcp_lector"
SEMILLA = 20261215
DIAS_HISTORIA = 45
MENSAJE_ALERTA = "No enviada: alerta creada al preparar la demostración, sin avisar a n8n"

RAIZ_REPOSITORIO = Path(__file__).resolve().parents[2]
SQL_ROL_MCP = RAIZ_REPOSITORIO / "mcp_server" / "sql" / "crear_rol_mcp_lector.sql"

TABLAS = (
    "usuarios",
    "categorias",
    "productos",
    "variantes",
    "proveedores",
    "compras",
    "detalle_compra",
    "ventas",
    "detalle_venta",
    "promociones",
    "devoluciones",
    "detalle_devolucion",
    "movimientos_inventario",
    "alertas_stock",
)

CODIGO_BASE_NO_PERMITIDA = 2
CODIGO_BASE_NO_EXISTE = 3


class BaseNoPermitida(Exception):
    """La base no termina en el sufijo permitido (o es una base prohibida): no se toca."""


class BaseNoExiste(Exception):
    """La base de demostración no existe todavía."""


class DatosIncoherentes(Exception):
    """La verificación final encontró un problema: se deshace todo."""


# ---------- Catálogo ficticio ----------


@dataclass(frozen=True)
class ProductoSpec:
    codigo: str
    nombre: str
    categoria: str
    costo: str
    venta: str
    descripcion: str
    tallas: tuple[str, ...]
    colores: tuple[str, ...]
    minimo: int
    proveedor: str
    popularidad: float


CATEGORIAS = ("Jeans", "Camisetas", "Vestidos", "Chaquetas", "Accesorios")

PROVEEDORES = {
    "denim": ProveedorCrear(
        nombre="Denim Panamá Import, S.A.",
        contacto="Rogelio Castillo",
        telefono="+507 6000-0101",
        email="pedidos@denimpanama.example",
    ),
    "textil": ProveedorCrear(
        nombre="Textiles del Istmo, S.A.",
        contacto="Marisol Quintero",
        telefono="+507 6000-0102",
        email="ventas@textilesdelistmo.example",
    ),
    "tropical": ProveedorCrear(
        nombre="Moda Tropical Distribuidores",
        contacto="Andrés Mendizábal",
        telefono="+507 6000-0103",
        email="compras@modatropical.example",
    ),
    "accesorios": ProveedorCrear(
        nombre="Accesorios Zona Libre",
        contacto="Yadira Samaniego",
        telefono="+507 6000-0104",
        email="pedidos@accesorioszl.example",
    ),
}

PRODUCTOS = (
    ProductoSpec("JEAN-SLIM", "Jean slim fit", "Jeans", "22.00", "45.50",
                 "Jean de corte ajustado en mezclilla elástica.",
                 ("30", "32", "34"), ("azul", "negro"), 4, "denim", 3),
    ProductoSpec("JEAN-MOM", "Jean mom fit", "Jeans", "24.00", "49.90",
                 "Jean de tiro alto y pierna recta.",
                 ("28", "30", "32"), ("azul", "celeste"), 4, "denim", 2),
    ProductoSpec("JEAN-REC", "Jean recto clásico", "Jeans", "20.00", "39.90",
                 "Jean recto de uso diario.",
                 ("32", "34", "36"), ("azul",), 4, "denim", 1.5),
    ProductoSpec("CAM-BAS", "Camiseta básica de algodón", "Camisetas", "6.50", "14.90",
                 "Camiseta de cuello redondo, algodón peinado.",
                 ("S", "M", "L"), ("blanco", "negro", "azul"), 5, "textil", 4),
    ProductoSpec("CAM-EST", "Camiseta estampada", "Camisetas", "8.00", "19.90",
                 "Camiseta con estampado frontal.",
                 ("M", "L"), ("gris", "rojo"), 4, "textil", 2),
    ProductoSpec("VES-FLO", "Vestido floral de verano", "Vestidos", "18.00", "39.00",
                 "Vestido ligero con estampado floral.",
                 ("S", "M", "L"), ("rosado", "amarillo"), 3, "textil", 2),
    ProductoSpec("VES-NEG", "Vestido negro casual", "Vestidos", "16.00", "34.50",
                 "Vestido negro de corte recto.",
                 ("S", "M"), ("negro",), 3, "textil", 1),
    ProductoSpec("CHA-MEZ", "Chaqueta de mezclilla", "Chaquetas", "28.00", "59.90",
                 "Chaqueta clásica de mezclilla.",
                 ("M", "L"), ("azul",), 3, "denim", 1),
    ProductoSpec("CHA-ROM", "Chaqueta rompevientos", "Chaquetas", "17.00", "36.00",
                 "Chaqueta ligera e impermeable para la lluvia.",
                 ("M", "L", "XL"), ("verde", "negro"), 3, "tropical", 1),
    ProductoSpec("GOR-DEP", "Gorra deportiva", "Accesorios", "11.00", "12.50",
                 "Gorra ajustable de poliéster.",
                 ("Única",), ("negro", "blanco", "rojo"), 5, "accesorios", 1),
    ProductoSpec("CIN-CUE", "Cinturón de cuero", "Accesorios", "17.00", "19.00",
                 "Cinturón de cuero con hebilla metálica.",
                 ("Única",), ("marrón", "negro"), 2, "accesorios", 1),
    ProductoSpec("SOM-PAJ", "Sombrero de paja", "Accesorios", "8.00", "18.50",
                 "Sombrero de paja toquilla para el sol.",
                 ("Única",), ("natural",), 3, "tropical", 1),
    ProductoSpec("CAR-MAN", "Cartera de mano", "Accesorios", "14.00", "29.90",
                 "Cartera de mano con cierre.",
                 ("Única",), ("negro", "beige"), 3, "accesorios", 1),
)  # fmt: skip

# Variantes con historia guionada: (mínimo, compra inicial, unidades vendidas en el guion, papel).
# Stock final = compra inicial - vendidas.
ESPECIALES = {
    "JEAN-SLIM-32-AZU": (MINIMO_DEMO, 14, 8, "demo"),  # 6 = mínimo + 1
    "CAM-BAS-M-NEG": (4, 20, 17, "bajo"),  # 3
    "VES-FLO-M-ROS": (3, 12, 10, "bajo"),  # 2
    "CHA-ROM-L-NEG": (3, 10, 8, "bajo"),  # 2
    "CIN-CUE-UN-MAR": (2, 8, 7, "bajo"),  # 1
    "GOR-DEP-UN-NEG": (5, 15, 15, "agotada"),  # 0
    "JEAN-SLIM-34-NEG": (4, 12, 12, "agotada"),  # 0
}
# Variantes que entran con `stock_inicial` (movimiento `inventario_inicial`) y no por compra.
INVENTARIO_INICIAL = {"SOM-PAJ-UN-NAT": 14, "CAR-MAN-UN-NEG": 10, "CAR-MAN-UN-BEI": 8}

# (nombre, descuento, inicio y fin como días respecto de hoy, categoría o None = toda la tienda).
PROMOCIONES = (
    ("Semana del jean", "20.00", -20, 25, "Jeans"),
    ("Camisetas de temporada", "15.00", -10, 10, "Camisetas"),
    ("Vestidos de verano", "10.00", -5, 30, "Vestidos"),
    ("Chaquetas para la lluvia", "8.00", -3, 14, "Chaquetas"),
    ("Accesorios al 25 %", "25.00", -12, 18, "Accesorios"),
    ("Fiestas de fin de año", "12.00", -8, 16, None),
    ("Liquidación de temporada", "20.00", -44, -27, None),  # vencida
)

MOTIVOS_DEVOLUCION = (
    "Talla incorrecta",
    "No le gustó el color",
    "Cambio de opinión",
    "No le quedó bien",
    "Regalo duplicado",
)


@dataclass
class VarianteSpec:
    sku: str
    producto: ProductoSpec
    talla: str
    color: str
    minimo: int
    stock_inicial: int = 0
    compra_inicial: int = 0
    vendidas: int = 0
    papel: str = "normal"


def _codigo(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.upper()


def _sku(producto: ProductoSpec, talla: str, color: str) -> str:
    talla_sku = "UN" if talla == "Única" else _codigo(talla)
    return f"{producto.codigo}-{talla_sku}-{_codigo(color)[:3]}"


def construir_variantes() -> list[VarianteSpec]:
    """Las variantes del catálogo, siempre en el mismo orden."""
    lista = []
    for producto in PRODUCTOS:
        for talla in producto.tallas:
            for color in producto.colores:
                base = _sku(producto, talla, color)
                spec = VarianteSpec(base, producto, talla, color, producto.minimo)
                if base in ESPECIALES:
                    minimo, compra, vendidas, papel = ESPECIALES[base]
                    spec.minimo, spec.compra_inicial, spec.vendidas, spec.papel = (
                        minimo,
                        compra,
                        vendidas,
                        papel,
                    )
                    if papel == "demo":
                        spec.sku = SKU_DEMO
                if base in INVENTARIO_INICIAL:
                    spec.stock_inicial = INVENTARIO_INICIAL[base]
                lista.append(spec)
    return lista


# ---------- Plan de la historia (puro: sin base de datos) ----------


@dataclass
class Evento:
    tipo: str  # compra | ajuste | venta | devolucion
    dia: int  # días respecto de hoy (negativos: el pasado)
    datos: dict = field(default_factory=dict)
    momento: datetime | None = None


@dataclass
class Plan:
    hoy: date
    dia_neto_negativo: date
    eventos: list[Evento]
    variantes: list[VarianteSpec]


def _momentos(hoy: date, ahora: datetime, dia: int, cuantos: int) -> list[datetime]:
    """Instantes crecientes dentro del día (Panamá). Hoy se reparte entre las 00:00 y ahora."""
    fecha = hoy + timedelta(days=dia)
    inicio = datetime(fecha.year, fecha.month, fecha.day, 8, 30, tzinfo=ZONA_PANAMA)
    fin = inicio + timedelta(hours=10)
    if dia == 0:
        # Hoy: desde la apertura si ya pasó al menos media hora; si no, desde la medianoche.
        if ahora - inicio < timedelta(minutes=30):
            inicio = datetime(fecha.year, fecha.month, fecha.day, 0, 0, tzinfo=ZONA_PANAMA)
        fin = ahora
    ancho = fin - inicio
    return [
        (inicio + ancho * (i + 1) // (cuantos + 1)).replace(microsecond=0) for i in range(cuantos)
    ]


def planificar(hoy: date, ahora: datetime) -> Plan:
    """Decide qué pasó cada día: compras, ajustes, ventas y devoluciones, con su hora.

    Simula el stock para que ninguna venta pida más de lo que hay. No usa la base de datos ni
    más azar que la semilla fija: el mismo día de hoy da siempre el mismo plan.
    """
    rng = random.Random(SEMILLA)
    lista = construir_variantes()
    por_sku = {v.sku: v for v in lista}
    stock = {v.sku: v.stock_inicial for v in lista}
    normales = [v for v in lista if v.papel == "normal"]
    for v in normales:
        if not v.stock_inicial:
            v.compra_inicial = rng.randint(16, 32)

    # Con "hoy" el día 1 del mes, "ayer" es del mes anterior: el día de neto negativo es hoy.
    dia_neg = -1 if hoy.day >= 2 else 0

    # Guion de las variantes especiales: ventas sueltas entre hace 40 y hace 2 días.
    guion: dict[int, dict[str, int]] = defaultdict(dict)
    for v in lista:
        restante = v.vendidas
        while restante:
            cantidad = min(restante, rng.randint(1, 3))
            dia = rng.randint(-40, -2)
            guion[dia][v.sku] = guion[dia].get(v.sku, 0) + cantidad
            restante -= cantidad

    forzadas = {-4: [("GOR-DEP-UN-BLA", 1)]}  # artículo con descuento limitado por el costo
    eventos_por_dia: dict[int, list[Evento]] = defaultdict(list)
    devoluciones_pendientes: dict[int, list[dict]] = defaultdict(list)
    claves = {"venta": 0, "documento": 0, "normales": 0, "doble": False}

    def vender(dia: int, lineas: list[tuple[str, int]], vendedor: bool) -> int:
        claves["venta"] += 1
        clave = claves["venta"]
        for sku, cantidad in lineas:
            stock[sku] -= cantidad
            assert stock[sku] >= 0, f"el plan vende de más: {sku}"
        eventos_por_dia[dia].append(
            Evento("venta", dia, {"clave": clave, "lineas": lineas, "vendedor": vendedor})
        )
        return clave

    def comprar(dia: int, lineas: list[tuple[str, int]], proveedor: str) -> None:
        claves["documento"] += 1
        for sku, cantidad in lineas:
            stock[sku] += cantidad
        eventos_por_dia[dia].append(
            Evento(
                "compra",
                dia,
                {
                    "proveedor": proveedor,
                    "lineas": lineas,
                    "documento": f"FAC-{hoy.year}-{1000 + claves['documento']:04d}",
                },
            )
        )

    def compras_por_proveedor(dia: int, pedidos: list[tuple[VarianteSpec, int]]) -> None:
        grupos: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for v, cantidad in pedidos:
            grupos[v.producto.proveedor].append((v.sku, cantidad))
        for proveedor in PROVEEDORES:
            if grupos.get(proveedor):
                comprar(dia, grupos[proveedor], proveedor)

    def lineas_al_azar() -> list[tuple[str, int]]:
        candidatas = [v for v in normales if stock[v.sku] - 1 >= v.minimo + 3]
        if not candidatas:
            return []
        cuantas = min(rng.choices([1, 2, 3], [55, 35, 10])[0], len(candidatas))
        lineas = []
        for _ in range(cuantas):
            v = rng.choices(candidatas, [c.producto.popularidad for c in candidatas])[0]
            candidatas.remove(v)
            cantidad = rng.choices([1, 2, 3], [70, 25, 5])[0]
            while cantidad > 1 and stock[v.sku] - cantidad < v.minimo + 3:
                cantidad -= 1
            lineas.append((v.sku, cantidad))
            if not candidatas:
                break
        return lineas

    def programar_devolucion(dia_venta: int, clave: int, lineas: list[tuple[str, int]]) -> None:
        """Cada 11 ventas normales una se devuelve (total o parcial); una, en dos veces."""
        claves["normales"] += 1
        if claves["normales"] % 11 != 5:
            return
        sku, cantidad = lineas[0]
        dia = dia_venta + 1 + claves["normales"] % 4
        if dia == dia_neg:
            dia += 1
        if dia > 0:
            return
        motivo = MOTIVOS_DEVOLUCION[claves["normales"] % len(MOTIVOS_DEVOLUCION)]
        if cantidad >= 2 and not claves["doble"]:
            claves["doble"] = True  # acumulado: 1 unidad ahora y 1 unidad después
            devoluciones_pendientes[dia].append(
                {"venta": clave, "lineas": [(sku, 1)], "motivo": motivo}
            )
            if dia + 2 <= 0 and dia + 2 != dia_neg:
                devoluciones_pendientes[dia + 2].append(
                    {"venta": clave, "lineas": [(sku, 1)], "motivo": motivo}
                )
            return
        devueltas = 1 if cantidad >= 2 and claves["normales"] % 2 else cantidad
        devoluciones_pendientes[dia].append(
            {"venta": clave, "lineas": [(sku, devueltas)], "motivo": motivo}
        )

    venta_grande = -1

    for dia in range(-DIAS_HISTORIA, 1):
        fecha = hoy + timedelta(days=dia)
        if dia == -DIAS_HISTORIA:
            compras_por_proveedor(dia, [(v, v.compra_inicial) for v in lista if v.compra_inicial])
            continue
        if dia in (-24, -12):
            compras_por_proveedor(
                dia,
                [(v, rng.randint(12, 18)) for v in normales if stock[v.sku] < 12],
            )
        if dia in (-20, -11, -6):
            candidatas = [v for v in normales if stock[v.sku] - 1 >= v.minimo + 3]
            v = rng.choice(candidatas)
            tipo, motivo = {
                -20: ("dano", "Prenda manchada en bodega"),
                -11: ("extravio", "Prenda no localizada tras revisar la bodega"),
                -6: ("conteo", "Conteo físico: falta 1 unidad"),
            }[dia]
            stock[v.sku] -= 1
            eventos_por_dia[dia].append(
                Evento("ajuste", dia, {"sku": v.sku, "tipo": tipo, "motivo": motivo})
            )

        if dia == dia_neg - 3:
            lineas = [("CHA-MEZ-M-AZU", 2), ("JEAN-MOM-30-AZU", 1), ("VES-FLO-L-AMA", 1)]
            venta_grande = vender(dia, lineas, vendedor=True)
        if dia == dia_neg:
            vender(dia, [("CAM-EST-M-GRI", 1)], vendedor=True)  # venta chica
        else:
            base = {0: 2, 1: 2, 2: 2, 3: 3, 4: 3, 5: 4, 6: 2}[fecha.weekday()]
            for _ in range(base + rng.randint(0, 1)):
                lineas = lineas_al_azar()
                if not lineas:
                    continue
                clave = vender(dia, lineas, vendedor=rng.random() < 0.75)
                programar_devolucion(dia, clave, lineas)
        if guion.get(dia):
            vender(dia, list(guion[dia].items()), vendedor=rng.random() < 0.75)
        if forzadas.get(dia):
            vender(dia, forzadas[dia], vendedor=True)

        for pendiente in devoluciones_pendientes.get(dia, []):
            for sku, cantidad in pendiente["lineas"]:
                stock[sku] += cantidad
            eventos_por_dia[dia].append(Evento("devolucion", dia, pendiente))
        if dia == dia_neg:  # devolución total de la venta grande: el día termina en negativo
            lineas = [("CHA-MEZ-M-AZU", 2), ("JEAN-MOM-30-AZU", 1), ("VES-FLO-L-AMA", 1)]
            for sku, cantidad in lineas:
                stock[sku] += cantidad
            eventos_por_dia[dia].append(
                Evento(
                    "devolucion",
                    dia,
                    {"venta": venta_grande, "lineas": lineas, "motivo": "No era la talla"},
                )
            )

    eventos = []
    for dia in sorted(eventos_por_dia):
        del_dia = eventos_por_dia[dia]
        for evento, momento in zip(del_dia, _momentos(hoy, ahora, dia, len(del_dia)), strict=True):
            evento.momento = momento
            eventos.append(evento)

    # Comprobaciones del plan: stock final de la prenda de la demostración y sin negativos.
    demo = por_sku[SKU_DEMO]
    assert stock[SKU_DEMO] == demo.minimo + 1, (
        "la prenda de la demostración no queda a 1 del mínimo"
    )
    assert all(s >= 0 for s in stock.values())
    return Plan(hoy, hoy + timedelta(days=dia_neg), eventos, lista)


# ---------- Protecciones ----------


def comprobar_nombre(nombre: str, sufijo: str) -> None:
    """Se niega a seguir si la base no termina en el sufijo permitido o está prohibida."""
    if nombre in BASES_PROHIBIDAS or not nombre.endswith(sufijo):
        raise BaseNoPermitida(
            f"La base '{nombre}' no termina en '{sufijo}': este comando borra y recrea los datos "
            "y solo se permite en una base de demostración."
        )


def comprobar_base(conexion: Connection, sufijo: str) -> str:
    """Comprueba el nombre REAL de la base conectada (no el de la URL) y lo devuelve."""
    nombre = conexion.scalar(text("SELECT current_database()"))
    comprobar_nombre(nombre, sufijo)
    return nombre


@contextmanager
def _sin_envios() -> Iterator[None]:
    """Garantiza que preparar la demostración no manda ningún webhook ni correo.

    Las alertas se encolan para enviarse al confirmar la transacción. Aquí el envío queda
    desactivado de dos formas: `_encolar` no hace nada (nada llega al hilo de envío) y `publicar`
    falla si alguien lo llama. Con eso, aunque `.env` tenga `N8N_WEBHOOK_URL`, no sale nada.
    """

    def no_encolar(motor: Engine, ids: list[int]) -> None:
        return None

    def no_publicar(*args: object, **kwargs: object) -> None:
        raise RuntimeError("preparar la demostración no envía webhooks")

    encolar, publicar = alertas._encolar, alertas.publicar
    alertas._encolar, alertas.publicar = no_encolar, no_publicar
    try:
        yield
    finally:
        alertas._encolar, alertas.publicar = encolar, publicar


@contextmanager
def _reloj_en(momento_actual: Callable[[], datetime]) -> Iterator[None]:
    """Los servicios leen `reloj.ahora`: se sustituye durante la siembra y se restituye siempre."""
    original = reloj.ahora
    reloj.ahora = momento_actual
    try:
        yield
    finally:
        reloj.ahora = original


# ---------- Siembra ----------

_SELLOS_CATALOGO = (
    ("usuarios", "creado_en"),
    ("productos", "creado_en"),
    ("productos", "actualizado_en"),
    ("variantes", "creado_en"),
    ("movimientos_inventario", "fecha"),
    ("alertas_stock", "emitida_en"),
    ("alertas_stock", "repuesta_en"),
    ("promociones", "creado_en"),
)
_ALERTAS = (("alertas_stock", "emitida_en"), ("alertas_stock", "repuesta_en"))
_SELLOS = {
    "compra": (("compras", "fecha"), ("movimientos_inventario", "fecha"), *_ALERTAS),
    "ajuste": (("movimientos_inventario", "fecha"), *_ALERTAS),
    "venta": (("ventas", "fecha"), ("movimientos_inventario", "fecha"), *_ALERTAS),
    "devolucion": (("devoluciones", "fecha"), ("movimientos_inventario", "fecha"), *_ALERTAS),
}


def _sellar(
    conexion: Connection,
    sesion: Session,
    momento: datetime,
    columnas: Sequence[tuple[str, str]],
) -> None:
    """Pone `momento` en lo que acaba de crearse. Los servicios dejan `now()` (el inicio de la
    transacción) en esas columnas: lo que aún vale `now()` es lo creado por el último servicio.

    Antes se confirma la sesión: tras el último servicio puede quedar abierto un punto de guardado
    (una lectura lo abre) y cerrarla después deshacería estos UPDATE.
    """
    sesion.commit()
    for tabla, columna in columnas:
        conexion.execute(
            text(f"UPDATE {tabla} SET {columna} = :m WHERE {columna} = now()"),  # noqa: S608
            {"m": momento},
        )


@dataclass
class Resumen:
    hoy: date
    base: str
    conteos: dict[str, int]
    ventas_mes: int
    total_ventas_mes: Decimal
    devoluciones_mes: Decimal
    neto_mes: Decimal
    dias_neto_negativo: list[date]
    sku_demo: str
    mcp: str
    emails: tuple[str, str] = (EMAIL_ADMIN, EMAIL_VENDEDOR)


def sembrar(
    motor: Engine,
    password_admin: str,
    password_vendedor: str,
    *,
    sufijo: str = SUFIJO_DEMO,
    ahora: datetime | None = None,
) -> Resumen:
    """Vacía las tablas y crea los datos de demostración, todo en UNA transacción.

    Comprueba antes de tocar nada que la base real termine en `sufijo` (por defecto `_demo`).
    Las pruebas pasan `sufijo="_test"` para usar `percha_test`. `ahora` (opcional) mueve el
    "hoy" de la historia hacia atrás: nunca puede ser posterior al reloj de la base.
    """
    with motor.connect() as conexion:
        transaccion = conexion.begin()
        try:
            resumen = _sembrar(conexion, password_admin, password_vendedor, sufijo, ahora)
            transaccion.commit()
        except BaseException:
            transaccion.rollback()
            raise
    return resumen


def _sembrar(
    conexion: Connection,
    password_admin: str,
    password_vendedor: str,
    sufijo: str,
    ahora: datetime | None,
) -> Resumen:
    base = comprobar_base(conexion, sufijo)
    conexion.execute(text("SET LOCAL lock_timeout = '15s'"))
    instante_base = conexion.scalar(text("SELECT now()"))
    ahora = (ahora or instante_base).astimezone(ZONA_PANAMA)
    if ahora > instante_base:
        raise ValueError("`ahora` no puede ser posterior al reloj de la base de datos.")
    hoy = ahora.date()
    plan = planificar(hoy, ahora)

    conexion.execute(
        text(
            "TRUNCATE usuarios, categorias, productos, variantes, movimientos_inventario, "
            "proveedores, compras, detalle_compra, ventas, detalle_venta, promociones, "
            "devoluciones, detalle_devolucion, alertas_stock RESTART IDENTITY CASCADE"
        )
    )

    sesion = Session(
        bind=conexion, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    try:
        with _sin_envios():
            _crear_historia(conexion, sesion, plan, ahora, password_admin, password_vendedor)
        sesion.close()
        conexion.execute(
            text(
                "UPDATE alertas_stock SET estado_envio = 'fallida', error_envio = :m "
                "WHERE estado_envio = 'pendiente'"
            ),
            {"m": MENSAJE_ALERTA},
        )
        problemas = verificar_datos(conexion)
        if problemas:
            raise DatosIncoherentes("; ".join(problemas))
        mcp = _conceder_lectura_mcp(conexion)
        return _resumen(conexion, hoy, base, mcp)
    finally:
        sesion.close()


def _dia(hoy: date, dia: int, hora: int, minuto: int = 0) -> datetime:
    fecha = hoy + timedelta(days=dia)
    return datetime(fecha.year, fecha.month, fecha.day, hora, minuto, tzinfo=ZONA_PANAMA)


def _crear_historia(
    conexion: Connection,
    sesion: Session,
    plan: Plan,
    ahora: datetime,
    password_admin: str,
    password_vendedor: str,
) -> None:
    hoy = plan.hoy
    inicio_catalogo = _dia(hoy, -DIAS_HISTORIA - 1, 9)

    admin = crear_usuario(
        sesion, NOMBRE_ADMIN, EMAIL_ADMIN, Rol.ADMINISTRADOR.value, password_admin
    )
    vendedor = crear_usuario(
        sesion, NOMBRE_VENDEDOR, EMAIL_VENDEDOR, Rol.VENDEDOR.value, password_vendedor
    )

    categoria_id = {nombre: categorias.crear_categoria(sesion, nombre).id for nombre in CATEGORIAS}
    proveedor_id = {
        clave: proveedores.crear_proveedor(sesion, datos).id for clave, datos in PROVEEDORES.items()
    }
    producto_id = {}
    for p in PRODUCTOS:
        producto = productos.crear_producto(
            sesion,
            ProductoCrear.model_validate(
                {
                    "nombre": p.nombre,
                    "descripcion": p.descripcion,
                    "categoria_id": categoria_id[p.categoria],
                    "precio_costo": p.costo,
                    "precio_venta": p.venta,
                }
            ),
        )
        producto_id[p.codigo] = producto.id
    variante_id = {}
    for v in plan.variantes:
        variante = variantes.crear_variante(
            sesion,
            producto_id[v.producto.codigo],
            VarianteCrear(
                sku=v.sku,
                talla=v.talla,
                color=v.color,
                stock_minimo=v.minimo,
                stock_inicial=v.stock_inicial,
            ),
            admin.id,
        )
        variante_id[v.sku] = variante.id
    precio_costo = {p.codigo: Decimal(p.costo) for p in PRODUCTOS}
    por_sku = {v.sku: v for v in plan.variantes}
    _sellar(conexion, sesion, inicio_catalogo, _SELLOS_CATALOGO)

    for nombre, pct, desde, hasta, categoria in PROMOCIONES:
        promocion = servicio_promociones.crear_promocion(
            sesion,
            admin.id,
            PromocionCrear.model_validate(
                {
                    "nombre": nombre,
                    "descuento_pct": pct,
                    "fecha_inicio": (hoy + timedelta(days=desde)).isoformat(),
                    "fecha_fin": (hoy + timedelta(days=hasta)).isoformat(),
                    **({"categoria_id": categoria_id[categoria]} if categoria else {}),
                }
            ),
        )
        sesion.commit()
        creada = min(_dia(hoy, desde, 8), ahora - timedelta(minutes=1), _dia(hoy, -1, 8))
        conexion.execute(
            text("UPDATE promociones SET creado_en = :m WHERE id = :id"),
            {"m": max(creada, inicio_catalogo), "id": promocion.id},
        )

    detalles: dict[int, dict[str, int]] = {}  # clave de venta -> sku -> id de detalle_venta
    ventas_hechas: dict[int, tuple[int, datetime]] = {}
    for evento in plan.eventos:
        momento = evento.momento
        datos = evento.datos
        with _reloj_en(lambda m=momento: m):
            if evento.tipo == "compra":
                articulos = [
                    {
                        "variante_id": variante_id[sku],
                        "cantidad": cantidad,
                        "costo_unitario": f"{precio_costo[por_sku[sku].producto.codigo]:.2f}",
                    }
                    for sku, cantidad in datos["lineas"]
                ]
                compras.registrar_compra(
                    sesion,
                    admin.id,
                    CompraCrear.model_validate(
                        {
                            "proveedor_id": proveedor_id[datos["proveedor"]],
                            "numero_documento": datos["documento"],
                            "articulos": articulos,
                        }
                    ),
                )
            elif evento.tipo == "ajuste":
                cuerpo = {
                    "variante_id": variante_id[datos["sku"]],
                    "tipo": datos["tipo"],
                    "motivo": datos["motivo"],
                }
                if datos["tipo"] == "conteo":
                    actual = conexion.scalar(
                        text("SELECT stock FROM variantes WHERE id = :id"),
                        {"id": cuerpo["variante_id"]},
                    )
                    cuerpo["stock_contado"] = actual - 1
                else:
                    cuerpo["cantidad"] = 1
                inventario.ajustar_inventario(sesion, admin.id, AjusteCrear.model_validate(cuerpo))
                sesion.commit()
            elif evento.tipo == "venta":
                usuario = vendedor if datos["vendedor"] else admin
                venta = ventas.registrar_venta(
                    sesion,
                    usuario,
                    VentaCrear.model_validate(
                        {
                            "articulos": [
                                {"variante_id": variante_id[sku], "cantidad": cantidad}
                                for sku, cantidad in datos["lineas"]
                            ]
                        }
                    ),
                )
                id_a_sku = {variante_id[sku]: sku for sku, _ in datos["lineas"]}
                detalles[datos["clave"]] = {id_a_sku[a.variante_id]: a.id for a in venta.articulos}
                ventas_hechas[datos["clave"]] = (venta.id, momento)
            else:
                venta_id, momento_venta = ventas_hechas[datos["venta"]]
                assert momento > momento_venta, "la devolución debe ser posterior a su venta"
                devoluciones.registrar_devolucion(
                    sesion,
                    vendedor,
                    DevolucionCrear.model_validate(
                        {
                            "venta_id": venta_id,
                            "motivo": datos["motivo"],
                            "prendas_en_buen_estado": True,
                            "articulos": [
                                {
                                    "detalle_venta_id": detalles[datos["venta"]][sku],
                                    "cantidad": cantidad,
                                }
                                for sku, cantidad in datos["lineas"]
                            ],
                        }
                    ),
                )
        _sellar(conexion, sesion, momento, _SELLOS[evento.tipo])


# ---------- Verificación ----------


def verificar_datos(conexion: Connection) -> list[str]:
    """Revisa lo que la demostración promete; devuelve los problemas (vacío = todo bien)."""
    consultas = {
        "stock distinto de la suma de movimientos": (
            "SELECT count(*) FROM (SELECT v.id FROM variantes v LEFT JOIN movimientos_inventario m "
            "ON m.variante_id = v.id GROUP BY v.id, v.stock "
            "HAVING v.stock <> COALESCE(SUM(m.cantidad), 0)) t"
        ),
        "stock_resultante distinto del acumulado": (
            "SELECT count(*) FROM (SELECT stock_resultante, SUM(cantidad) OVER "
            "(PARTITION BY variante_id ORDER BY id) AS acumulado FROM movimientos_inventario) t "
            "WHERE stock_resultante <> acumulado"
        ),
        "saldo histórico negativo": "SELECT count(*) FROM movimientos_inventario "
        "WHERE stock_resultante < 0",
        "movimientos fuera de orden cronológico": (
            "SELECT count(*) FROM (SELECT fecha, lag(fecha) OVER (PARTITION BY variante_id "
            "ORDER BY id) AS anterior FROM movimientos_inventario) t WHERE anterior > fecha"
        ),
        "fechas futuras": (
            "SELECT (SELECT count(*) FROM ventas WHERE fecha > now()) "
            "+ (SELECT count(*) FROM compras WHERE fecha > now()) "
            "+ (SELECT count(*) FROM devoluciones WHERE fecha > now()) "
            "+ (SELECT count(*) FROM movimientos_inventario WHERE fecha > now()) "
            "+ (SELECT count(*) FROM alertas_stock WHERE emitida_en > now())"
        ),
        **{
            f"filas de {tabla} sin fecha de demostración (aún valen now())": (
                f"SELECT count(*) FROM {tabla} WHERE {columna} = now()"
            )
            for tabla, columna in (
                ("ventas", "fecha"),
                ("compras", "fecha"),
                ("devoluciones", "fecha"),
                ("movimientos_inventario", "fecha"),
                ("alertas_stock", "emitida_en"),
                ("alertas_stock", "repuesta_en"),
                ("productos", "creado_en"),
                ("variantes", "creado_en"),
                ("usuarios", "creado_en"),
                ("promociones", "creado_en"),
            )
        },
        "movimientos con fecha distinta de su documento": (
            "SELECT (SELECT count(*) FROM movimientos_inventario m JOIN ventas d "
            "ON m.venta_id = d.id WHERE m.fecha <> d.fecha) "
            "+ (SELECT count(*) FROM movimientos_inventario m JOIN compras d "
            "ON m.compra_id = d.id WHERE m.fecha <> d.fecha) "
            "+ (SELECT count(*) FROM movimientos_inventario m JOIN devoluciones d "
            "ON m.devolucion_id = d.id WHERE m.fecha <> d.fecha)"
        ),
        "devoluciones no posteriores a su venta": (
            "SELECT count(*) FROM devoluciones d JOIN ventas v ON v.id = d.venta_id "
            "WHERE d.fecha <= v.fecha"
        ),
        "ventas con una promoción no vigente ese día": (
            "SELECT count(*) FROM detalle_venta dv JOIN ventas v ON v.id = dv.venta_id "
            "JOIN promociones p ON p.id = dv.promocion_id "
            "WHERE (v.fecha AT TIME ZONE 'UTC' - interval '5 hours')::date "
            "NOT BETWEEN p.fecha_inicio AND p.fecha_fin"
        ),
    }
    return [
        f"{descripcion}: {cantidad}"
        for descripcion, consulta in consultas.items()
        if (cantidad := conexion.scalar(text(consulta)))
    ]


# ---------- Permisos del rol de la IA ----------


def _tablas_mcp() -> list[str]:
    """Las tablas que el script SQL del MCP concede (una sola fuente de la verdad)."""
    coincidencia = re.search(
        r"GRANT SELECT ON TABLE\s+(.*?)\s+TO mcp_lector;", SQL_ROL_MCP.read_text(encoding="utf-8"),
        re.DOTALL,
    )  # fmt: skip
    if coincidencia is None:
        raise RuntimeError("No se encontró la lista de tablas en crear_rol_mcp_lector.sql.")
    return [t.strip() for t in coincidencia.group(1).split(",") if t.strip()]


def _conceder_lectura_mcp(conexion: Connection) -> str:
    """Si el rol existe, le da en esta base los mismos SELECT que el script del MCP (nunca
    `usuarios`). Devuelve `concedido`, `rol_no_existe` o `sin_permiso`."""
    existe = conexion.scalar(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": ROL_MCP})
    if not existe:
        return "rol_no_existe"
    comillas = conexion.dialect.identifier_preparer.quote
    rol = comillas(ROL_MCP)
    base = comillas(conexion.scalar(text("SELECT current_database()")))
    tablas = ", ".join(comillas(t) for t in _tablas_mcp())
    sentencias = (
        f"REVOKE ALL ON DATABASE {base} FROM {rol}",
        f"GRANT CONNECT ON DATABASE {base} TO {rol}",
        f"REVOKE ALL ON SCHEMA public FROM {rol}",
        f"GRANT USAGE ON SCHEMA public TO {rol}",
        f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {rol}",
        f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {rol}",
        f"GRANT SELECT ON TABLE {tablas} TO {rol}",
        f"REVOKE ALL ON TABLE usuarios FROM {rol}",
    )
    try:
        with conexion.begin_nested():
            for sentencia in sentencias:
                conexion.exec_driver_sql(sentencia)
    except SQLAlchemyError:
        return "sin_permiso"
    return "concedido"


# ---------- Resumen ----------


def _resumen(conexion: Connection, hoy: date, base: str, mcp: str) -> Resumen:
    conteos = {t: conexion.scalar(text(f"SELECT count(*) FROM {t}")) for t in TABLAS}  # noqa: S608
    primero_mes = datetime(hoy.year, hoy.month, 1, tzinfo=ZONA_PANAMA)
    siguiente = (primero_mes + timedelta(days=32)).replace(day=1)
    limites = {"ini": primero_mes, "fin": siguiente}
    dia = "(fecha AT TIME ZONE 'UTC' - interval '5 hours')::date"
    ventas_dia = dict(
        conexion.execute(
            text(
                f"SELECT {dia}, sum(total) FROM ventas "  # noqa: S608
                "WHERE fecha >= :ini AND fecha < :fin GROUP BY 1"
            ),
            limites,
        ).all()
    )
    devueltas_dia = dict(
        conexion.execute(
            text(
                f"SELECT {dia}, sum(monto_reembolso) FROM devoluciones "  # noqa: S608
                "WHERE fecha >= :ini AND fecha < :fin GROUP BY 1"
            ),
            limites,
        ).all()
    )
    ventas_mes = conexion.scalar(
        text("SELECT count(*) FROM ventas WHERE fecha >= :ini AND fecha < :fin"), limites
    )
    total = sum(ventas_dia.values(), Decimal(0))
    devuelto = sum(devueltas_dia.values(), Decimal(0))
    negativos = sorted(
        d
        for d in set(ventas_dia) | set(devueltas_dia)
        if ventas_dia.get(d, Decimal(0)) - devueltas_dia.get(d, Decimal(0)) < 0
    )
    return Resumen(hoy, base, conteos, ventas_mes, total, devuelto, total - devuelto, negativos,
                   SKU_DEMO, mcp)  # fmt: skip


# ---------- Migraciones y comando ----------


def _url_texto(url: object) -> str:
    return url.render_as_string(hide_password=False)  # type: ignore[attr-defined]


def aplicar_migraciones(url: object) -> None:
    """`alembic upgrade head` con la API de Python (`uv run alembic.exe` está bloqueado)."""
    config = Config()  # sin alembic.ini: así no se reconfigura el logging
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "migrations")
    )
    config.set_main_option("sqlalchemy.url", _url_texto(url).replace("%", "%%"))
    command.upgrade(config, "head")


def url_de_demostracion(url_base: str):
    """La URL de `DATABASE_URL` con SOLO el nombre de la base cambiado a `percha_demo`."""
    return make_url(url_base).set(database=NOMBRE_BASE_DEMO)


def _existe_la_base(url: object) -> bool | None:
    """Pregunta a PostgreSQL (desde su base de mantenimiento `postgres`, solo una consulta de
    lectura) si la base de `url` existe. `None` si no se pudo preguntar. No se usa el SQLSTATE del
    error de conexión porque psycopg no lo trae al fallar al conectar."""
    mantenimiento = create_engine(
        url.set(database="postgres"),  # type: ignore[attr-defined]
        connect_args={"connect_timeout": 5},
    )
    try:
        with mantenimiento.connect() as conexion:
            return bool(
                conexion.scalar(
                    text("SELECT 1 FROM pg_database WHERE datname = :nombre"),
                    {"nombre": url.database},  # type: ignore[attr-defined]
                )
            )
    except SQLAlchemyError:
        return None
    finally:
        mantenimiento.dispose()


def abrir_motor(url: object) -> Engine:
    """Motor de la base; si la base no existe lanza `BaseNoExiste` (sin mostrar la URL)."""
    motor = create_engine(url, connect_args={"connect_timeout": 5})  # type: ignore[arg-type]
    try:
        with motor.connect():
            pass
    except OperationalError:
        motor.dispose()
        if _existe_la_base(url) is False:
            raise BaseNoExiste from None
        raise
    return motor


def preparar(
    url: object,
    password_admin: str,
    password_vendedor: str,
    *,
    sufijo: str = SUFIJO_DEMO,
) -> Resumen:
    """Comprueba la base, migra hasta `head` y siembra. Es lo que hace el comando."""
    motor = abrir_motor(url)
    try:
        with motor.connect() as conexion:
            comprobar_base(conexion, sufijo)
        aplicar_migraciones(url)
        return sembrar(motor, password_admin, password_vendedor, sufijo=sufijo)
    finally:
        motor.dispose()


def _pedir_password(rol: str) -> str:
    while True:
        password = getpass.getpass(f"Contraseña del {rol} (mínimo {LARGO_MINIMO_PASSWORD}): ")
        if len(password) < LARGO_MINIMO_PASSWORD:
            print(f"Debe tener al menos {LARGO_MINIMO_PASSWORD} caracteres.", file=sys.stderr)
            continue
        if len(password) > LARGO_MAXIMO_PASSWORD:
            print(f"No puede pasar de {LARGO_MAXIMO_PASSWORD} caracteres.", file=sys.stderr)
            continue
        if password != getpass.getpass(f"Repite la contraseña del {rol}: "):
            print("Las contraseñas no coinciden.", file=sys.stderr)
            continue
        return password


def _url_de_configuracion() -> str:
    from app.config import get_settings

    return get_settings().database_url


def _imprimir_resumen(resumen: Resumen) -> None:
    mes = f"{resumen.hoy:%m/%Y}"
    print()
    print(
        f"Datos de demostración listos en la base '{resumen.base}' (hoy: {resumen.hoy:%d/%m/%Y})."
    )
    print("Registros por tabla:")
    for tabla, cantidad in resumen.conteos.items():
        print(f"  {tabla:<24}{cantidad:>6}")
    print(
        f"Ventas del mes ({mes}): {resumen.ventas_mes}, por un total de {resumen.total_ventas_mes}."
    )
    print(f"Devoluciones del mes: {resumen.devoluciones_mes}. Neto del mes: {resumen.neto_mes}.")
    if resumen.dias_neto_negativo:
        dias = ", ".join(f"{d:%d/%m}" for d in resumen.dias_neto_negativo)
        print(f"Días del mes con neto negativo: {dias}.")
    print(
        f"Prenda de la demostración: SKU {resumen.sku_demo} (queda a 1 unidad de su stock mínimo, "
        "sin alerta abierta: una venta de 1 unidad dispara la alerta)."
    )
    print(f"Usuarios: administrador {resumen.emails[0]} y vendedor {resumen.emails[1]}.")
    print("Alertas abiertas: quedan 'fallida' (no se envió nada al preparar la demostración).")
    textos = {
        "concedido": f"Rol {ROL_MCP}: SELECT concedido en esta base (nunca sobre usuarios).",
        "rol_no_existe": (
            f"Rol {ROL_MCP}: no existe; el asistente de IA no podrá consultar esta base hasta "
            "que un administrador de PostgreSQL ejecute mcp_server/sql/crear_rol_mcp_lector.sql "
            f"en {resumen.base} y vuelvas a correr este comando."
        ),
        "sin_permiso": (
            f"Rol {ROL_MCP}: no se pudieron conceder permisos (el usuario no es dueño de la base)."
        ),
    }
    print(textos[resumen.mcp])
    print()
    print("Para usar la demostración, en tu .env cambia el nombre de la base a percha_demo en:")
    print("  DATABASE_URL")
    print("  MCP_DATABASE_URL")
    print("y reinicia el backend. Para volver a los datos reales, vuelve a poner 'percha'.")


def _explicar_base_inexistente() -> None:
    print(
        f"La base '{NOMBRE_BASE_DEMO}' no existe y este comando no puede crearla: el usuario de la "
        "aplicación no tiene el permiso CREATEDB.\n"
        "Créala una vez en pgAdmin:\n"
        "  1. Conéctate al servidor con un usuario administrador (por ejemplo postgres).\n"
        "  2. Clic derecho en Databases > Create > Database...\n"
        f"  3. Database: {NOMBRE_BASE_DEMO}. Owner: el mismo usuario de DATABASE_URL (percha).\n"
        "  4. Pestaña Definition: Encoding UTF8 y el mismo Collation y Character type que la base "
        "'percha' (míralos en sus Properties; no uses 'C').\n"
        "  5. Save, y vuelve a correr: uv run python -m app.preparar_demo",
        file=sys.stderr,
    )


def main(argumentos: Sequence[str] | None = None) -> int:
    argparse.ArgumentParser(
        description="Prepara los datos de demostración de Percha en la base percha_demo."
    ).parse_args(argumentos)

    try:
        url = url_de_demostracion(_url_de_configuracion())
    except Exception:  # sin detalles: el mensaje original podría incluir datos de la conexión
        print("No se pudo leer DATABASE_URL. Revisa el archivo .env.", file=sys.stderr)
        return 1

    try:
        motor = abrir_motor(url)
        try:
            with motor.connect() as conexion:
                comprobar_base(conexion, SUFIJO_DEMO)
        finally:
            motor.dispose()
    except BaseNoPermitida as error:
        print(f"Me niego a continuar. {error}", file=sys.stderr)
        return CODIGO_BASE_NO_PERMITIDA
    except BaseNoExiste:
        _explicar_base_inexistente()
        return CODIGO_BASE_NO_EXISTE
    except SQLAlchemyError:
        print(
            "No se pudo usar PostgreSQL. Revisa DATABASE_URL y que esté encendido.", file=sys.stderr
        )
        return 1

    print(f"Se vaciarán y recrearán TODOS los datos de la base '{NOMBRE_BASE_DEMO}'.")
    print(f"Usuarios fijos: {EMAIL_ADMIN} (administrador) y {EMAIL_VENDEDOR} (vendedor).")
    password_admin = _pedir_password("administrador")
    password_vendedor = _pedir_password("vendedor")

    try:
        resumen = preparar(url, password_admin, password_vendedor, sufijo=SUFIJO_DEMO)
    except BaseNoPermitida as error:
        print(f"Me niego a continuar. {error}", file=sys.stderr)
        return CODIGO_BASE_NO_PERMITIDA
    except BaseNoExiste:
        _explicar_base_inexistente()
        return CODIGO_BASE_NO_EXISTE
    except DatosIncoherentes as error:
        print(f"La verificación final falló y no se guardó nada: {error}", file=sys.stderr)
        return 1
    except OperationalError:
        print(
            "No se pudo vaciar la base (¿hay un backend o pgAdmin usándola?). No se cambió nada. "
            "Apaga el backend que use percha_demo y vuelve a intentar.",
            file=sys.stderr,
        )
        return 1
    except SQLAlchemyError:
        # Sin detalles: el mensaje original puede incluir la URL de la base.
        print("Falló una operación de la base de datos. No se guardó nada.", file=sys.stderr)
        return 1
    except Exception as error:
        print(f"No se pudo preparar la demostración ({type(error).__name__}).", file=sys.stderr)
        return 1
    _imprimir_resumen(resumen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
